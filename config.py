import os

class Config:
    # Chave secreta para criptografia de sessões e cookies de login
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'plimplan_chave_secreta_super_protegida_2026'
    # Caminho absoluto do banco de dados local
    DATABASE = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'plimplan.db')