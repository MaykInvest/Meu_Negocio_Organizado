# ============================================================
# app.py  ->  AS PÁGINAS DO SITE (Flask)
# Rodar: python app.py   (abra http://127.0.0.1:5000/)
# Arquivos: app.py | database.py (buscas e gravações no banco) | .env (NUNCA no Git) | templates/*.html | static/main.css
#
# MAPA  (Ctrl+F por "PÁGINA:" para pular entre as seções)
#   0. INÍCIO                 configuração + ajudantes usados por várias páginas
#   1. PÁGINA: VISÃO GERAL    "/"                       -> index.html
#   2. PÁGINA: PRODUTOS       "/produtos"               -> produtos.html
#                             "/produtos/<id>/estoque"  (ajustar estoque)
#   3. PÁGINA: NOVO PRODUTO   "/produtos/novo"          -> novo_produto.html  (cadastrar)
#                             "/produtos/<id>/editar"   -> novo_produto.html  (o mesmo formulário, já preenchido)
#                             "/produtos/<id>/excluir"  -> confirmar_exclusao.html
#   4. PÁGINA: VENDAS         "/vendas"                 -> vendas.html
#                             "/clientes/cadastrar"     (formulário da página)
#   5. PÁGINA: FINANCEIRO     "/financeiro"             -> financeiro.html
#                             "/adicionar_despesa" e "/excluir_despesa"
#   6. FIM                    liga o servidor
#
# Dentro de cada página, a ordem é sempre a mesma:
#   AJUDANTES  = contas, filtros e validações daquela página
#   TELA       = @app.route que abre o HTML com render_template
#   AÇÕES      = @app.route dos botões e formulários (cadastrar, editar, excluir...)
#
# database.alguma_coisa(...) = função que está no database.py (é lá que se fala com o Supabase)
# flash("texto", "sucesso"/"erro") = mensagem que aparece na PRÓXIMA página
# ============================================================
import math
import os
from datetime import date

from flask import Flask, abort, flash, redirect, render_template, request, url_for
from postgrest.exceptions import APIError      # erro que o Supabase devolve quando recusa algo

import database                                # o nosso arquivo database.py



# ############################################################
# 0. INÍCIO  (configuração e ajudantes usados por várias páginas)
# ############################################################

# ---------- CONFIGURAÇÃO ----------
# O .env já foi carregado pelo database.py (no "import database" ali em cima).
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "troque-esta-chave")   # o flash() precisa disto


# ---------- DINHEIRO ----------
# No HTML:  {{ preco|brl }}  ->  R$ 1.234,50
@app.template_filter("brl")
def brl(valor):
    texto = f"{float(valor or 0):,.2f}"                                        # 1234.5 -> "1,234.50"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")  # troca vírgula e ponto


# ---------- NÚMEROS ----------
def para_numero(texto):
    """'19,90' ou '19.90' -> 19.9. Devolve None se não for número."""
    try:
        numero = float(str(texto).strip().replace(",", "."))
    except ValueError:
        return None
    return numero if math.isfinite(numero) else None                           # recusa "nan" e "inf"


def inteiro(texto):
    """'7' -> 7. Devolve None se não for um número inteiro de 0 para cima."""
    numero = para_numero(texto)
    if numero is None or numero < 0 or numero != int(numero):
        return None
    return int(numero)




# ############################################################
# 1. PÁGINA: VISÃO GERAL   ->   "/"   ->   templates/index.html
# ############################################################

# ---------- TELA ----------
@app.route("/")
def index():
    # ESCREVA AQUI: busque os dados e faça as contas. Você já tem prontas, no database.py:
    #   database.listar_produtos()  database.listar_vendas()  database.listar_despesas()
    # Exemplo do padrão (descomente e adapte):  total = sum(d["valor"] for d in database.listar_despesas())
    # Depois envie para o HTML:  render_template("index.html", total_despesas=total)
    return render_template("index.html")




# ############################################################
# 2. PÁGINA: PRODUTOS   ->   "/produtos"   ->   templates/produtos.html
# ############################################################


# ---------- AJUDANTES ----------
def url_produtos(busca="", categoria="", ancora=""):
    """Endereço da página Produtos mantendo os filtros (usado ao salvar o estoque)."""
    filtros = {k: v for k, v in (("busca", busca), ("categoria", categoria)) if v}
    return url_for("produtos", _anchor=ancora or None, **filtros)


# ---------- TELA ----------
@app.route("/produtos")
def produtos():
    lista = database.listar_produtos()                         # todos os produtos (cartões e total)
    busca = request.args.get("busca", "").strip()              # ?busca=...
    categoria = request.args.get("categoria", "").strip()      # ?categoria=... ("" = todas)
    encontrados = database.filtrar_produtos(lista, busca, categoria)   # só os que batem com a busca

    unidades = sum(p["estoque"] for p in lista)
    repor = sum(1 for p in lista if p["estoque"] <= p["minimo"])
    valor_estoque = sum(p["estoque"] * p["custo"] for p in lista)

    return render_template("produtos.html",
                           produtos=encontrados,                       # a TABELA usa a lista filtrada
                           total_produtos=len(lista),                  # os CARTÕES usam o total
                           busca=busca,
                           categoria=categoria,
                           categorias=database.listar_sugestoes()["categorias"],
                           unidades=unidades,
                           repor=repor,
                           valor_estoque=valor_estoque)


# ---------- AÇÃO: AJUSTAR ESTOQUE ----------
# Botão "Salvar" de cada linha. Define a NOVA QUANTIDADE TOTAL (tinha 10, digitou 7 -> fica 7).
@app.route("/produtos/<int:produto_id>/estoque", methods=["POST"])
def atualizar_estoque(produto_id):
    quantidade = inteiro(request.form.get("quantidade"))
    if quantidade is None:
        flash("A quantidade precisa ser um número inteiro (0 ou mais).", "erro")
    else:
        try:
            p = database.alterar_produto(produto_id, {"quantidade_estoque": quantidade})   # None = nada mudou
        except APIError as e:
            flash("Não foi possível atualizar: " + str(e.message), "erro")
        else:
            if p:
                flash(f'Estoque de "{p["nome"]}" ({p["marca"]}) atualizado para {quantidade} un.', "sucesso")
            else:
                flash("Não foi possível atualizar (produto não encontrado ou sem permissão de alteração no banco).", "erro")
    return redirect(url_produtos(request.form.get("busca", "").strip(),
                             request.form.get("categoria", "").strip(),
                             f"produto-{produto_id}"))




# ############################################################
# 3. PÁGINA: NOVO PRODUTO   ->   "/produtos/novo"   ->   templates/novo_produto.html
# Cadastrar, editar e excluir um produto.
# ############################################################

# ---------- AJUDANTES (validação do formulário, usada ao cadastrar e ao editar) ----------
def validar_produto(f):
    """Devolve (dados_prontos_para_o_banco, lista_de_erros)."""
    textos = {"nome": "o nome", "marca": "a marca", "categoria": "a categoria", "fornecedor": "o fornecedor"}
    dados = {campo: f.get(campo, "").strip() for campo in textos}
    erros = [f"Informe {textos[campo]} do produto." for campo, valor in dados.items() if not valor]

    custo = para_numero(f.get("custo_compra"))
    insumos = para_numero(f.get("custo_embalagem_insumos"))
    preco = para_numero(f.get("preco_venda"))
    estoque = inteiro(f.get("quantidade_estoque"))

    if custo is None or custo < 0:
        erros.append("Custo de compra inválido.")
    if insumos is None or insumos < 0:
        erros.append("Custo de embalagem/insumos inválido.")
    if preco is None or preco <= 0:
        erros.append("O preço de venda precisa ser maior que zero.")
    if estoque is None:
        erros.append("A quantidade em estoque precisa ser um número inteiro (0 ou mais).")

    if not erros:    # só junta os números se TUDO estiver certo
        dados.update(custo_compra=custo, custo_embalagem_insumos=insumos,
                     preco_venda=preco, quantidade_estoque=estoque)
    return dados, erros


# ---------- TELA: CADASTRAR  ->  "/produtos/novo"  ->  templates/novo_produto.html ----------
# GET = mostra o formulário vazio | POST = recebe o formulário preenchido
@app.route("/produtos/novo", methods=["GET", "POST"])
def novo_produto():
    valores, erros = {}, []

    if request.method == "POST":
        valores = request.form                                   # devolve o que a pessoa digitou
        dados, erros = validar_produto(request.form)             # 1) campos válidos?
        if not erros and database.produto_ja_existe(dados["nome"], dados["marca"]):
            erros.append(f'O produto "{dados["nome"]}" da marca "{dados["marca"]}" já está cadastrado.')  # 2) repetido?

        if not erros:                                            # 3) salva
            try:
                database.inserir_produto(dados)
            except APIError as e:
                if "23505" in str(e):                            # 23505 = o banco recusou duplicado
                    erros.append(f'O produto "{dados["nome"]}" da marca "{dados["marca"]}" já está cadastrado.')
                else:
                    erros.append("Não foi possível salvar: " + str(e.message))
            else:
                flash(f'Produto "{dados["nome"]}" ({dados["marca"]}) cadastrado com sucesso!', "sucesso")
                return redirect(url_for("produtos"))

    return render_template("novo_produto.html", valores=valores, erros=erros, **database.listar_sugestoes())


# ---------- TELA: EDITAR  ->  "/produtos/<id>/editar"  ->  templates/novo_produto.html ----------
@app.route("/produtos/<int:produto_id>/editar", methods=["GET", "POST"])
def editar_produto(produto_id):
    produto = database.buscar_produto(produto_id) or abort(404)       # 404 = produto não existe
    valores, erros = produto, []                             # GET: os campos vêm com os dados atuais
    voltar = url_for("produtos") + f"#produto-{produto_id}"  # volta para a mesma linha da tabela

    if request.method == "POST":
        valores = request.form
        dados, erros = validar_produto(request.form)
        if not erros and database.produto_ja_existe(dados["nome"], dados["marca"], ignorar_id=produto_id):
            erros.append(f'Já existe outro produto "{dados["nome"]}" da marca "{dados["marca"]}".')

        if not erros:
            try:
                alterado = database.alterar_produto(produto_id, dados)   # None = nada mudou
            except APIError as e:
                if getattr(e, "code", None) == "23505" or "23505" in str(e):   # o banco recusou duplicado
                    erros.append(f'Já existe outro produto "{dados["nome"]}" da marca "{dados["marca"]}".')
                else:
                    erros.append("Não foi possível salvar: " + str(getattr(e, "message", e)))
            else:
                if not alterado:
                    erros.append("Não foi possível salvar (sem permissão de alteração no banco).")
                else:
                    flash(f'Produto "{dados["nome"]}" ({dados["marca"]}) atualizado com sucesso!')
                    return redirect(voltar)

    return render_template("novo_produto.html", valores=valores, erros=erros,
                           titulo="Editar produto", subtitulo="Altere os dados e clique em salvar. Para remover o produto, use o botão Excluir.",
                           botao="Salvar alterações", cancelar=voltar,
                           excluir_url=url_for("excluir_produto", produto_id=produto_id),
                           **database.listar_sugestoes())


# ---------- TELA: EXCLUIR  ->  "/produtos/<id>/excluir"  ->  templates/confirmar_exclusao.html ----------
# GET = mostra a pergunta "tem certeza?" | POST = o usuário confirmou, apaga de verdade
@app.route("/produtos/<int:produto_id>/excluir", methods=["GET", "POST"])
def excluir_produto(produto_id):
    produto = database.buscar_produto(produto_id) or abort(404)

    if request.method == "POST":
        try:
            apagado = database.apagar_produto(produto_id)    # None = nada foi apagado
        except APIError as e:
            if "23503" in str(e):                            # 23503 = existem registros ligados a este produto
                flash("Não é possível excluir: este produto já tem registros ligados a ele (ex.: compras).", "erro")
            else:
                flash("Não foi possível excluir: " + str(getattr(e, "message", e)), "erro")
            return redirect(url_for("editar_produto", produto_id=produto_id))

        if not apagado:
            flash("Não foi possível excluir (sem permissão de exclusão no banco).", "erro")
            return redirect(url_for("editar_produto", produto_id=produto_id))

        flash(f'Produto "{produto["nome"]}" ({produto["marca"]}) excluído.')
        return redirect(url_for("produtos"))

    return render_template("confirmar_exclusao.html", produto=produto)




# ############################################################
# 4. PÁGINA: VENDAS   ->   "/vendas"   ->   templates/vendas.html
# ############################################################

# ---------- TELA ----------
@app.route("/vendas")
def vendas():
    lista = database.listar_vendas()
    total = sum(v["quantidade"] * v["preco"] for v in lista)
    return render_template("vendas.html", vendas=lista, total=total)


# ---------- AÇÃO: CADASTRAR CLIENTE ----------
CAMPOS_CLIENTE = ["nome", "cpf", "telefone", "data_nascimento",
                  "cep", "rua", "numero", "bairro", "cidade", "estado", "complemento"]   # = nomes dos campos do formulário


@app.route("/clientes/cadastrar", methods=["POST"])
def cadastrar_cliente():
    # Lê todos os campos de uma vez. Campo vazio vira None (NULL no banco).
    dados = {campo: request.form.get(campo, "").strip() or None for campo in CAMPOS_CLIENTE}
    if dados["estado"]:
        dados["estado"] = dados["estado"].upper()

    if not dados["nome"] or not dados["telefone"]:
        flash("Nome e telefone são obrigatórios.", "erro")
    else:
        try:
            database.inserir_cliente(dados)
        except APIError as e:
            flash("Não foi possível cadastrar o cliente: " + str(e.message), "erro")
        else:
            flash(f'Cliente "{dados["nome"]}" cadastrado com sucesso!', "sucesso")
    return redirect(url_for("vendas"))




# ############################################################
# 5. PÁGINA: FINANCEIRO   ->   "/financeiro"   ->   templates/financeiro.html
# ############################################################

# ---------- AJUDANTES (tipos de despesa e gráfico) ----------
TIPOS_DESPESA = ["Fixa", "Variável"]     # os mesmos do <select> do financeiro.html

def historico_12_meses(vendas_lista, despesas_lista):
    """Dados do gráfico: 5 listas com 12 posições (uma por mês, do mais antigo ao atual)."""
    # 1) monta os 12 meses como texto "AAAA-MM"
    ano, mes = date.today().year, date.today().month
    meses = []
    for _ in range(12):
        meses.insert(0, f"{ano}-{mes:02d}")
        mes -= 1
        if mes == 0:                      # passou de janeiro: volta para dezembro do ano anterior
            mes, ano = 12, ano - 1

    # 2) soma tudo no mês certo (a data "2026-12-08" -> mês "2026-12" = primeiros 7 caracteres)
    receita = dict.fromkeys(meses, 0)
    custos = dict.fromkeys(meses, 0)
    despesas = dict.fromkeys(meses, 0)
    for v in vendas_lista:
        m = v["data"][:7]
        if m in receita:                  # data fora dos 12 meses não entra
            receita[m] += v["quantidade"] * v["preco"]
            custos[m] += v["quantidade"] * v["custo"]
    for d in despesas_lista:
        m = d["data"][:7]
        if m in despesas:
            despesas[m] += d["valor"]

    # 3) devolve no formato do gráfico (Chart.js)
    return {"labels": [m[5:] + "/" + m[:4] for m in meses],            # "2026-12" -> "12/2026"
            "receita": [round(receita[m], 2) for m in meses],
            "custos": [round(custos[m], 2) for m in meses],
            "despesas": [round(despesas[m], 2) for m in meses],
            "resultado": [round(receita[m] - custos[m] - despesas[m], 2) for m in meses]}


# ---------- TELA ----------
@app.route("/financeiro")
def financeiro():
    vendas_lista = database.listar_vendas()
    despesas_lista = database.listar_despesas()
    receita = sum(v["quantidade"] * v["preco"] for v in vendas_lista)   # quanto entrou
    custos = sum(v["quantidade"] * v["custo"] for v in vendas_lista)    # quanto custou o que foi vendido
    despesas = sum(d["valor"] for d in despesas_lista)                  # internet, anúncios...
    return render_template("financeiro.html",
                           receita=receita, custos=custos, despesas=despesas,
                           resultado=receita - custos - despesas,
                           lista_despesas=despesas_lista,
                           historico=historico_12_meses(vendas_lista, despesas_lista))


# ---------- AÇÃO: ADICIONAR DESPESA ----------
@app.route("/adicionar_despesa", methods=["POST"])
def adicionar_despesa():
    descricao = request.form.get("descricao", "").strip()
    tipo = request.form.get("tipo", "")
    valor = para_numero(request.form.get("valor"))

    if not descricao:
        flash("Informe a descrição da despesa.", "erro")
    elif tipo not in TIPOS_DESPESA:
        flash("Escolha o tipo da despesa (Fixa ou Variável).", "erro")
    elif valor is None or valor <= 0:
        flash("O valor da despesa precisa ser maior que zero.", "erro")
    else:
        try:
            database.inserir_despesa({"descricao": descricao, "tipo": tipo, "valor": round(valor, 2)})
        except APIError as e:
            flash("Não foi possível salvar a despesa: " + str(e.message), "erro")
        else:
            flash(f'Despesa "{descricao}" adicionada.', "sucesso")
    return redirect(url_for("financeiro"))


# ---------- AÇÃO: EXCLUIR DESPESA ----------
@app.route("/excluir_despesa", methods=["POST"])
def excluir_despesa():
    id_despesa = request.form.get("id", type=int)        # o id vem do campo escondido; None se inválido
    if id_despesa is None:
        flash("Despesa inválida.", "erro")
    else:
        try:
            despesa = database.apagar_despesa(id_despesa)    # None = nada foi apagado
        except APIError as e:
            flash("Não foi possível excluir: " + str(e.message), "erro")
        else:
            if despesa:
                flash(f'Despesa "{despesa["descricao"]}" excluída.', "sucesso")
            else:
                flash("Despesa não encontrada (ou sem permissão de exclusão no banco).", "erro")
    return redirect(url_for("financeiro"))




# ############################################################
# 6. FIM  (liga o servidor)
# ############################################################


if __name__ == "__main__":
    # debug só liga com FLASK_DEBUG=1 no .env. NUNCA em produção (deixa rodar código pelo navegador).
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
