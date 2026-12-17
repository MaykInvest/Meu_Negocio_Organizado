# ============================================================
# app.py  ->  BACKEND: conecta no Supabase, faz as contas e define as páginas
# Arquivos: app.py | .env (segredos, NUNCA no Git) | templates/ (produtos, vendas, financeiro .html) | static/main.css
# Como rodar: python app.py   (abra http://127.0.0.1:5000/)
# Páginas: /  (Produtos)  |  /vendas  |  /financeiro
# ============================================================

import os                                       # ler as variáveis do .env

from dotenv import load_dotenv                  # lê o arquivo .env
from flask import Flask, render_template, request, redirect, url_for       # Flask = o app | render_template = abre um HTML da pasta templates/
from supabase import create_client              # cria a conexão com o Supabase


# ============================================================
# 1) CONEXÃO COM O SUPABASE
# O arquivo .env (na pasta do projeto) precisa ter:
#     SUPABASE_URL=https://SEU-PROJETO.supabase.co
#     SUPABASE_KEY=sua-chave-aqui        (Supabase -> Project Settings -> API)
# Se aparecer KeyError: falta uma dessas linhas no .env. Nunca escreva a chave no código.
# ============================================================
load_dotenv()                                                               # carrega o .env
app = Flask(__name__)                                                       # cria o app
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])   # conexão (usada nas funções abaixo)

ESTOQUE_MINIMO = 5          # até esta quantidade o produto aparece como "Repor" (a tabela não tem coluna de mínimo)


# ============================================================
# 2) DADOS: uma função para cada lista que o site usa
# Cada função devolve uma lista de dicionários NO FORMATO que as páginas esperam.
# Quando um módulo ganhar tabela, só a função dele muda.
# ============================================================

# ---------- PRODUTOS: lê a tabela real "produtos_loja" (se o nome mudar, mude aqui) ----------
def listar_produtos():
    # select("*") = todas as colunas | order("nome") = ordem alfabética | .data = as linhas
    linhas = supabase.table("produtos_loja").select("*").order("nome").execute().data

    # Converte as colunas do banco para o formato do site. "or 0" evita erro se a coluna estiver vazia (NULL)
    return [{"nome": l["nome"],
             "marca": l["marca"],
             "custo": (l["custo_compra"] or 0) + (l["custo_embalagem_insumos"] or 0),   # custo total do produto
             "preco": l["preco_venda"] or 0,
             "estoque": l["quantidade_estoque"] or 0,
             "minimo": ESTOQUE_MINIMO}
            for l in linhas]


# ---------- VENDAS: ainda com dados de EXEMPLO ----------
# TODO (equipe): quando existir a tabela de vendas, troque o corpo desta função por uma consulta
# como a de cima, convertendo para: data, cliente, produto, quantidade, preco, custo
def listar_vendas():
    return [
        {"data": "2026-12-03", "cliente": "Carla",  "produto": "Essência Floral 50ml",     "quantidade": 2, "preco": 129.90, "custo": 70.00},
        {"data": "2026-12-08", "cliente": "Bruno",  "produto": "Perfume Amadeirado 100ml", "quantidade": 1, "preco": 189.90, "custo": 95.00},
        {"data": "2026-12-12", "cliente": "Marina", "produto": "Sabonete Artesanal",       "quantidade": 5, "preco": 14.90,  "custo": 6.50},
    ]


# ---------- DESPESAS: ainda com dados de EXEMPLO ----------
# TODO (equipe): troque pelo banco. Formato: descricao, tipo ("Fixa" ou "Variável"), valor
def listar_despesas():
    return [
        {"descricao": "Internet",           "tipo": "Fixa",     "valor": 80.00},
        {"descricao": "Anúncios Instagram", "tipo": "Variável", "valor": 40.00},
    ]


# ============================================================
# 3) FILTRO "brl": mostra dinheiro no formato brasileiro
# No HTML:  {{ preco|brl }}   ->   R$ 1.234,50
# ============================================================
@app.template_filter("brl")
def brl(valor):
    texto = f"{float(valor or 0):,.2f}"                                     # 1234.5 -> "1,234.50"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


# ============================================================
# 4) PÁGINAS: cada função busca os dados, faz as contas e abre o HTML
# ============================================================

# ---------- PRODUTOS (e estoque)  ->  "/"  ->  templates/produtos.html ----------
@app.route("/")
def produtos():
    lista = listar_produtos()
    unidades = sum(p["estoque"] for p in lista)                             # soma do estoque de todos
    repor = sum(1 for p in lista if p["estoque"] <= p["minimo"])            # quantos estão no mínimo ou abaixo
    valor_estoque = sum(p["estoque"] * p["custo"] for p in lista)           # dinheiro parado no estoque
    return render_template("produtos.html", produtos=lista, unidades=unidades,
                           repor=repor, valor_estoque=valor_estoque)


# ---------- VENDAS  ->  "/vendas"  ->  templates/vendas.html ----------
@app.route("/vendas")
def vendas():
    lista = listar_vendas()
    total = sum(v["quantidade"] * v["preco"] for v in lista)                # soma de todas as vendas
    return render_template("vendas.html", vendas=lista, total=total)


# ---------- FINANCEIRO  ->  "/financeiro"  ->  templates/financeiro.html ----------
@app.route("/financeiro")
def financeiro():
    vendas_lista, despesas_lista = listar_vendas(), listar_despesas()
    receita = sum(v["quantidade"] * v["preco"] for v in vendas_lista)       # tudo que entrou nas vendas
    custos = sum(v["quantidade"] * v["custo"] for v in vendas_lista)        # custo do que foi vendido
    despesas = sum(d["valor"] for d in despesas_lista)                      # internet, anúncios...
    return render_template("financeiro.html", receita=receita, custos=custos, despesas=despesas,
                           resultado=receita - custos - despesas,           # o que sobra (ou falta)
                           lista_despesas=despesas_lista)

# ALTERAÇÕES: CRIAÇÃO DE ROTA DE CADASTRO
# ---------- CADASTRAR CLIENTE ----------
@app.route("/clientes/cadastrar", methods=["POST"])
def cadastrar_cliente():

    nome = request.form.get("nome", "").strip()
    cpf = request.form.get("cpf", "").strip()
    telefone = request.form.get("telefone", "").strip()
    data_nascimento = request.form.get("data_nascimento") or None

    cep = request.form.get("cep", "").strip()
    rua = request.form.get("rua", "").strip()
    numero = request.form.get("numero", "").strip()
    bairro = request.form.get("bairro", "").strip()
    cidade = request.form.get("cidade", "").strip()
    estado = request.form.get("estado", "").strip().upper()
    complemento = request.form.get("complemento", "").strip()

    if not nome or not telefone:
        return "Nome e telefone são obrigatórios.", 400

    try:
        supabase.table("clientes_loja").insert({
            "nome": nome,
            "cpf": cpf or None,
            "telefone": telefone,
            "data_nascimento": data_nascimento,
            "cep": cep or None,
            "rua": rua or None,
            "numero": numero or None,
            "bairro": bairro or None,
            "cidade": cidade or None,
            "estado": estado or None,
            "complemento": complemento or None
        }).execute()

        return redirect(url_for("vendas"))

    except Exception as erro:
        print("Erro ao cadastrar cliente:", erro)
        return "Não foi possível cadastrar o cliente.", 500

# ---------- INÍCIO DO SERVIDOR ----------
if __name__ == "__main__":
    app.run(debug=True)                      # debug=True só para estudar. NUNCA em produção
