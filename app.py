# ============================================================
# app.py  ->  ARQUIVO PRINCIPAL: cria o app e define as rotas
# Conecta: templates/ (HTML), static/ (CSS e JS), banco.py (Supabase)
# Como rodar: python app.py   (depois abra http://127.0.0.1:5000/)
# ============================================================

from flask import Flask, render_template   # Flask = o app | render_template = abre um HTML da pasta templates/

# Cria o app. __name__ diz ao Flask onde estao as pastas templates/ e static/
app = Flask(__name__)


# ------------------------------------------------------------
# ROTAS (cada rota liga um endereco do navegador a uma funcao)
# ------------------------------------------------------------

@app.route("/")                        # endereco: http://127.0.0.1:5000/
def inicio():
    # Abre templates/index.html e manda o HTML pronto para o navegador
    return render_template("index.html")


# ------------------------------------------------------------
# INICIO DO SERVIDOR
# ------------------------------------------------------------

# So roda se voce executar este arquivo diretamente (python app.py)
if __name__ == "__main__":
    app.run(debug=True)                # debug=True: reinicia ao salvar e mostra erros. NUNCA use em producao