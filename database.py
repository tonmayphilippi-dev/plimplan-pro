import sqlite3
import os
from config import Config

def inicializar_banco():
    # Extrai o caminho puro do banco a partir da URI de configuração
    if hasattr(Config, 'SQLALCHEMY_DATABASE_URI'):
        db_path = Config.SQLALCHEMY_DATABASE_URI.replace('sqlite:///', '')
    else:
        db_path = getattr(Config, 'DATABASE', 'plimplan.db')

    # Garante a criação da pasta e conecta de forma segura
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Criação das tabelas
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            senha TEXT NOT NULL
        )
    ''')
    
    conn.commit()
    conn.close()
    print("Banco de dados inicializado com sucesso!")

if __name__ == '__main__':
    inicializar_banco()
