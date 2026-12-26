import os
import sqlite3
import uuid
import requests
from contextlib import contextmanager
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config
from database import inicializar_banco

app = Flask(__name__)
app.config.from_object(Config)
inicializar_banco()

INFINITEPAY_LINKS_URL = "https://api.checkout.infinitepay.io/links"
INFINITEPAY_CHECK_URL = "https://api.checkout.infinitepay.io/payment_check"

# ==============================================================================
# CONFIGURAÇÃO DO CONTROLE DE ACESSO (SESSÃO)
# ==============================================================================
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = "Acesso restrito. Por favor, realize o login."

class UsuarioLogado(UserMixin):
    def __init__(self, id, email, plano):
        self.id = id
        self.email = email
        self.plano = plano

# ==============================================================================
# GERENCIADOR DE CONEXÃO BLINDADO (ZERO LOCKS)
# ==============================================================================
@contextmanager
def obter_conexao_banco():
    db_uri = app.config.get('SQLALCHEMY_DATABASE_URI', 'sqlite:///plimplan.db')
    db_path = db_uri.replace('sqlite:///', '')

    conn = sqlite3.connect(db_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        yield conn
    except sqlite3.Error as e:
        app.logger.error(f"Erro operacional no banco de dados: {e}")
        raise e
    finally:
        conn.close()

@login_manager.user_loader
def load_user(user_id):
    try:
        with obter_conexao_banco() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, email, plano FROM usuarios WHERE id = ?", (user_id,))
            u = cursor.fetchone()
            if u:
                return UsuarioLogado(id=u['id'], email=u['email'], plano=u['plano'])
    except Exception as e:
        app.logger.error(f"Falha ao carregar usuário {user_id}: {e}")
    return None

# ==============================================================================
# ROTAS DE AUTENTICAÇÃO
# ==============================================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        senha = request.form.get('senha', '')

        if not email or not senha:
            return "E-mail e senha são obrigatórios.", 400

        with obter_conexao_banco() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, email, senha, plano FROM usuarios WHERE email = ?", (email,))
            u = cursor.fetchone()

        if u and check_password_hash(u['senha'], senha):
            user_obj = UsuarioLogado(id=u['id'], email=u['email'], plano=u['plano'])
            login_user(user_obj)
            return redirect(url_for('index'))

        return "Acesso Negado: Credenciais inválidas ou não registradas.", 401

    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        senha = request.form.get('senha', '')

        plano = 'gratis'

        senha_hash = generate_password_hash(senha)

        try:
            with obter_conexao_banco() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO usuarios (email, senha, plano) VALUES (?, ?, ?)",
                    (email, senha_hash, plano)
                )
                conn.commit()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            return "Operador já cadastrado com esse e-mail.", 400

    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# ==============================================================================
# ROTAS OPERACIONAIS GERAIS
# ==============================================================================

@app.route('/')
@login_required
def index():
    return render_template('index.html')

@app.route('/dashboard')
@login_required
def dashboard():
    with obter_conexao_banco() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT canal, preco_venda, custo, custo_total, lucro, margem_pct FROM produtos WHERE usuario_id = ? ORDER BY criado_em DESC",
            (current_user.id,)
        )
        produtos = [dict(row) for row in cursor.fetchall()]

    return render_template('dashboard.html', produtos=produtos, plano=current_user.plano)

# ==============================================================================
# LOGICA DA CALCULADORA DE PRECIFICAÇÃO
# ==============================================================================

@app.route('/calcular', methods=['POST'])
@login_required
def calcular():
    d = request.json or {}
    try:
        pv = float(d.get('preco_venda', 0))
        custo_base = float(d.get('custo', 0))
        margem_desejada = float(d.get('margem_desejada', 0))
        frete = float(d.get('frete', 0))
        embalagem = float(d.get('embalagem', 0))
        trafego = float(d.get('trafego', 0))
        imposto = float(d.get('imposto', 0))
        taxa_comissao = float(d.get('taxa_comissao', 0))
        taxa_fixa = float(d.get('taxa_fixa', 0))

        valor_imposto = pv * (imposto / 100.0)
        valor_comissao = pv * (taxa_comissao / 100.0)

        custo_total = custo_base + frete + embalagem + trafego + valor_imposto + valor_comissao + taxa_fixa
        lucro = pv - custo_total

        margem_real = (lucro / pv * 100.0) if pv > 0 else 0
        roi = (lucro / custo_base * 100.0) if custo_base > 0 else 0

        taxas_variaveis_pct = (imposto + taxa_comissao) / 100.0
        divisor_minimo = (1.0 - taxas_variaveis_pct)
        preco_minimo = (custo_base + frete + embalagem + trafego + taxa_fixa) / divisor_minimo if divisor_minimo > 0 else custo_base

        divisor_ideal = (1.0 - taxas_variaveis_pct - (margem_desejada / 100.0))
        preco_ideal = (custo_base + frete + embalagem + trafego + taxa_fixa) / divisor_ideal if divisor_ideal > 0 else preco_minimo

        with obter_conexao_banco() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO produtos (usuario_id, canal, preco_venda, custo, custo_total, lucro, margem_pct, roi, preco_minimo, preco_ideal)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (current_user.id, d.get('canal', 'personalizado'), pv, custo_base, custo_total, lucro, margem_real, roi, preco_minimo, preco_ideal))
            conn.commit()

        return jsonify({
            "lucro": f"{lucro:.2f}",
            "margem_pct": f"{margem_real:.1f}",
            "roi": f"{roi:.1f}",
            "custo_total": f"{custo_total:.2f}",
            "preco_minimo": f"{preco_minimo:.2f}",
            "preco_ideal": f"{preco_ideal:.2f}"
        })
    except Exception as e:
        app.logger.error(f"Erro no processamento do cálculo: {e}")
        return jsonify({"erro": "Falha interna ao processar os dados de precificação."}), 400

# ==============================================================================
# BALCÃO DE NEGÓCIOS (MURAL DO ECOSSISTEMA)
# ==============================================================================

@app.route('/balcao/anunciar', methods=['POST'])
@login_required
def balcao_anunciar():
    d = request.json or {}
    try:
        with obter_conexao_banco() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO anuncios (usuario_id, tipo, titulo, descricao, preco, quantidade, contato)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (current_user.id, d.get('tipo'), d.get('titulo'), d.get('descricao'), float(d.get('preco', 0)), d.get('quantidade'), d.get('contato')))
            conn.commit()
        return jsonify({"ok": True, "mensagem": "Anúncio publicado com sucesso!"})
    except Exception as e:
        app.logger.error(f"Erro ao publicar anúncio: {e}")
        return jsonify({"erro": "Não foi possível registrar o anúncio."}), 400

@app.route('/balcao/lista', methods=['GET'])
@login_required
def balcao_lista():
    try:
        with obter_conexao_banco() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT a.tipo, a.titulo, a.descricao, a.preco, a.quantidade, a.contato, u.email as anunciante
                FROM anuncios a
                JOIN usuarios u ON a.usuario_id = u.id
                ORDER BY a.criado_em DESC
            """)
            anuncios = [dict(row) for row in cursor.fetchall()]
        return jsonify(anuncios)
    except Exception as e:
        app.logger.error(f"Erro ao listar balcão: {e}")
        return jsonify({"erro": "Erro ao carregar dados do mural."}), 500

# ==============================================================================
# ROTAS DE PAGAMENTO (INFINITEPAY)
# ==============================================================================

@app.route('/checkout', methods=['POST'])
@login_required
def checkout():
    order_nsu = f"user-{current_user.id}-{uuid.uuid4().hex[:8]}"

    payload = {
        "handle": app.config['INFINITEPAY_HANDLE'],
        "items": [{
            "quantity": 1,
            "price": app.config['PLIMPLAN_PRO_PRICE_CENTAVOS'],
            "description": "PlimPlan Pro - Assinatura"
        }],
        "order_nsu": order_nsu,
        "redirect_url": app.config['DOMAIN_URL'] + '/checkout/sucesso',
        "webhook_url": app.config['DOMAIN_URL'] + '/webhook/infinitepay',
        "customer": {
            "email": current_user.email
        }
    }

    try:
        resp = requests.post(INFINITEPAY_LINKS_URL, json=payload, timeout=10)
        data = resp.json()
        link_url = data.get('url') or data.get('link') or data.get('checkout_url')

        if not link_url:
            app.logger.error(f"Resposta inesperada da InfinitePay ao criar link: {data}")
            return jsonify({"erro": "Não foi possível gerar o link de pagamento."}), 400

        with obter_conexao_banco() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE usuarios SET pending_order_nsu = ? WHERE id = ?",
                (order_nsu, current_user.id)
            )
            conn.commit()

        return jsonify({'url': link_url})
    except Exception as e:
        app.logger.error(f"Erro ao criar link de checkout InfinitePay: {e}")
        return jsonify({"erro": "Não foi possível iniciar o pagamento."}), 400

@app.route('/checkout/sucesso')
@login_required
def checkout_sucesso():
    return render_template('checkout_sucesso.html')

@app.route('/checkout/cancelado')
@login_required
def checkout_cancelado():
    return render_template('checkout_cancelado.html')

@app.route('/webhook/infinitepay', methods=['POST'])
def webhook_infinitepay():
    data = request.get_json(silent=True) or {}
    order_nsu = data.get('order_nsu')
    transaction_nsu = data.get('transaction_nsu')
    slug = data.get('invoice_slug')

    if not order_nsu or not transaction_nsu or not slug:
        app.logger.error(f"Webhook InfinitePay com payload incompleto: {data}")
        return jsonify({"erro": "payload incompleto"}), 400

    try:
        check_payload = {
            "handle": app.config['INFINITEPAY_HANDLE'],
            "order_nsu": order_nsu,
            "transaction_nsu": transaction_nsu,
            "slug": slug
        }
        check_resp = requests.post(INFINITEPAY_CHECK_URL, json=check_payload, timeout=10)
        check_data = check_resp.json()
    except Exception as e:
        app.logger.error(f"Erro ao confirmar pagamento com InfinitePay: {e}")
        return jsonify({"erro": "falha na confirmação"}), 400

    if check_data.get('success') and check_data.get('paid'):
        try:
            with obter_conexao_banco() as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE usuarios SET plano = ?, pending_order_nsu = NULL WHERE pending_order_nsu = ?",
                    ('pro', order_nsu)
                )
                conn.commit()
            app.logger.info(f"Pagamento confirmado via InfinitePay. Plano PRO liberado para order_nsu={order_nsu}")
        except Exception as e:
            app.logger.error(f"Falha ao atualizar plano para order_nsu {order_nsu}: {e}")
            return jsonify({"erro": "falha ao atualizar plano"}), 400

        return jsonify({"ok": True}), 200

    app.logger.error(f"payment_check não confirmou pagamento para order_nsu={order_nsu}: {check_data}")
    return jsonify({"erro": "pagamento não confirmado"}), 400

# ==============================================================================
# EXECUÇÃO DO SERVIDOR (PRODUÇÃO / RENDER)
# ==============================================================================
if __name__ == '__main__':
    porta = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=porta)
