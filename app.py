import os
import sqlite3
import uuid
import requests
from contextlib import contextmanager
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

INFINITEPAY_LINKS_URL = "https://api.checkout.infinitepay.io/links"
INFINITEPAY_CHECK_URL = "https://api.checkout.infinitepay.io/payment_check"

# ==============================================================================
# CONFIGURAÇÃO DO CONTROLE DE ACESSO (SESSÃO)
# ======================================
