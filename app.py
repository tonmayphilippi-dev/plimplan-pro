import sqlite3
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

# CONFIGURAÇÃO DO CONTROLE DE ACESSO (SESSÃO)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

class UsuarioLogado(UserMixin):
    def __init__(self, id, email, plano):
        self.id = id
        self.email = email
        self.plano = plano

@login_manager.user_loader
def load_user(user_id):
    # Extrai o caminho do banco da URI do SQLAlchemy, ou usa o padrão se não encontrar
db_uri = app.config.get('SQLALCHEMY_DATABASE_URI', 'sqlite:///plimplan.db')
db_path = db_uri.replace('sqlite:///', '')

conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT id, email, plano FROM usuarios WHERE id = ?", (user_id,))
    u = cursor.fetchone()
    conn.close()
    if u:
        return UsuarioLogado(id=u[0], email=u[1], plano=u[2])
    return None

# ==================== ROTAS DE AUTENTICAÇÃO ====================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip()
        senha = request.form['senha']
        
        # Extrai o caminho do banco da URI do SQLAlchemy, ou usa o padrão se não encontrar
db_uri = app.config.get('SQLALCHEMY_DATABASE_URI', 'sqlite:///plimplan.db')
db_path = db_uri.replace('sqlite:///', '')

conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, email, senha, plano FROM usuarios WHERE email = ?", (email,))
        u = cursor.fetchone()
        conn.close()
        
        if u and check_password_hash(u[2], senha):
            user_obj = UsuarioLogado(id=u[0], email=u[1], plano=u[3])
            login_user(user_obj)
            return redirect(url_for('index'))
        
        return "Acesso Negado: Credenciais inválidas ou não registradas.", 401
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email'].strip()
        senha = request.form['senha']
        plano = request.form.get('plano', 'gratis')
        
        senha_hash = generate_password_hash(senha)
        
        try:
            conn = sqlite3.connect(app.config['DATABASE'])
            cursor = conn.cursor()
            cursor.execute("INSERT INTO usuarios (email, senha, plano) VALUES (?, ?, ?)", (email, senha_hash, plano))
            conn.commit()
            conn.close()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            return "Operador já cadastrado com esse e-mail.", 400
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# ==================== ROTAS OPERACIONAIS GERAIS ====================

@app.route('/')
@login_required
def index():
    return render_template('index.html')

@app.route('/dashboard')
@login_required
def dashboard():
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT canal, preco_venda, custo, custo_total, lucro, margem_pct FROM produtos WHERE usuario_id = ? ORDER BY criado_em DESC", (current_user.id,))
    produtos = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return render_template('dashboard.html', produtos=produtos, plano=current_user.plano)

# ==================== LOGICA DA CALCULADORA PRECIFICAÇÃO ====================

@app.route('/calcular', methods=['POST'])
@login_required
def calcular():
    d = request.json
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

        # 1. Deduções em cima do Preço de Venda
        valor_imposto = pv * (imposto / 100.0)
        valor_comissao = pv * (taxa_comissao / 100.0)
        
        # Custo Total Logístico + Operacional
        custo_total = custo_base + frete + embalagem + trafego + valor_imposto + valor_comissao + taxa_fixa
        
        # Lucro Líquido e Margem Real
        lucro = pv - custo_total
        margem_real = (lucro / pv * 100.0) if pv > 0 else 0
        roi = (lucro / custo_base * 100.0) if custo_base > 0 else 0

        # Preço de Equilíbrio (Break-Even) e Sugerido Racional
        taxas_variaveis_pct = (imposto + taxa_comissao) / 100.0
        divisor_minimo = (1.0 - taxas_variaveis_pct)
        preco_minimo = (custo_base + frete + embalagem + trafego + taxa_fixa) / divisor_minimo if divisor_minimo > 0 else custo_base

        divisor_ideal = (1.0 - taxas_variaveis_pct - (margem_desejada / 100.0))
        preco_ideal = (custo_base + frete + embalagem + trafego + taxa_fixa) / divisor_ideal if divisor_ideal > 0 else preco_minimo

        # Salvar Cenário Automaticamente no Histórico
        conn = sqlite3.connect(app.config['DATABASE'])
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO produtos (usuario_id, canal, preco_venda, custo, custo_total, lucro, margem_pct, roi, preco_minimo, preco_ideal)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (current_user.id, d.get('canal', 'personalizado'), pv, custo_base, custo_total, lucro, margem_real, roi, preco_minimo, preco_ideal))
        conn.commit()
        conn.close()

        return jsonify({
            "lucro": f"{lucro:.2f}",
            "margem_pct": f"{margem_real:.1f}",
            "roi": f"{roi:.1f}",
            "custo_total": f"{custo_total:.2f}",
            "preco_minimo": f"{preco_minimo:.2f}",
            "preco_ideal": f"{preco_ideal:.2f}"
        })
    except Exception as e:
        return jsonify({"erro": str(e)}), 400

# ==================== BALCÃO DE NEGÓCIOS (MURAL DO ECOSSISTEMA) ====================

@app.route('/balcao/anunciar', methods=['POST'])
@login_required
def balcao_anunciar():
    d = request.json
    try:
        conn = sqlite3.connect(app.config['DATABASE'])
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO anuncios (usuario_id, tipo, titulo, descricao, preco, quantidade, contato)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (current_user.id, d.get('tipo'), d.get('titulo'), d.get('descricao'), float(d.get('preco', 0)), d.get('quantidade'), d.get('contato')))
        conn.commit()
        conn.close()
        return jsonify({"ok": True, "mensagem": "Anúncio publicado com sucesso!"})
    except Exception as e:
        return jsonify({"erro": str(e)}), 400

@app.route('/balcao/lista', methods=['GET'])
@login_required
def balcao_lista():
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("""
        SELECT a.tipo, a.titulo, a.descricao, a.preco, a.quantidade, a.contato, u.email as anunciante 
        FROM anuncios a 
        JOIN usuarios u ON a.usuario_id = u.id 
        ORDER BY a.criado_em DESC
    """)
    anuncios = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(anuncios)
if __name__ == '__main__':
    import os
    # A nuvem vai injetar a porta correta na variável PORT, se não houver, usa a 5000
    porta = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=porta)
