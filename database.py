import sqlite3
import os
from config import Config

def inicializar_banco():
    if hasattr(Config, 'SQLALCHEMY_DATABASE_URI'):
        db_path = Config.SQLALCHEMY_DATABASE_URI.replace('sqlite:///', '')
    else:
        db_path = getattr(Config, 'DATABASE', 'plimplan.db')

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 1. Tabela de Usuários
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            senha TEXT NOT NULL,
            plano TEXT DEFAULT 'gratis',
            pending_order_nsu TEXT
        )
    ''')

    # Migração: bancos antigos não têm a coluna usada pelo checkout InfinitePay
    colunas = [linha[1] for linha in cursor.execute("PRAGMA table_info(usuarios)")]
    if 'pending_order_nsu' not in colunas:
        cursor.execute("ALTER TABLE usuarios ADD COLUMN pending_order_nsu TEXT")
    
    # 2. Tabela de Produtos (Calculadora)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            canal TEXT,
            preco_venda REAL,
            custo REAL,
            custo_total REAL,
            lucro REAL,
            margem_pct REAL,
            roi REAL,
            preco_minimo REAL,
            preco_ideal REAL,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
        )
    ''')

    # 3. Tabela de Anúncios (Balcão)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS anuncios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER NOT NULL,
            tipo TEXT,
            titulo TEXT,
            descricao TEXT,
            preco REAL,
            quantidade TEXT,
            contato TEXT,
            criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (usuario_id) REFERENCES usuarios (id)
        )
    ''')
    
    conn.commit()
    conn.close()
    print("Todas as tabelas foram alinhadas e inicializadas com sucesso!")

if __name__ == '__main__':
    inicializar_banco()
