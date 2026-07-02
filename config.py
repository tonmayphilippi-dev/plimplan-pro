import os


class Config:
    # Chave secreta para criptografia de sessões e cookies de login
    SECRET_KEY = os.environ.get('SECRET_KEY', 'plimplan_chave_secreta_padrao_2026')

    # Caminho do banco de dados (Render / Linux)
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(BASE_DIR, 'plimplan.db')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- InfinitePay ---
    INFINITEPAY_HANDLE = os.environ.get('INFINITEPAY_HANDLE')
    PLIMPLAN_PRO_PRICE_CENTAVOS = int(os.environ.get('PLIMPLAN_PRO_PRICE_CENTAVOS', 2990))

    # URL base do site em produção
    DOMAIN_URL = os.environ.get('DOMAIN_URL', 'http://localhost:10000')
