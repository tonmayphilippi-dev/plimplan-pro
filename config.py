import os

class Config:
    # Garante que a chave secreta funcione na nuvem ou use uma padrão localmente
    SECRET_KEY = os.environ.get('SECRET_KEY', 'plimplan_chave_secreta_padrao_2026')
    
    # Define o caminho do banco de dados de forma correta para o Linux da Render
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(BASE_DIR, 'plimplan.db')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
