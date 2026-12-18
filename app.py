# ============================================================
# app.py  ->  BACKEND: conecta no Supabase, faz as contas e define as páginas
# Arquivos: app.py | .env (segredos, NUNCA no Git) | templates/ (produtos, vendas, financeiro .html) | static/main.css
# Como rodar: python app.py   (abra http://127.0.0.1:5000/)
# Páginas: /  (Produtos)  |  /vendas  |  /financeiro
# ============================================================
import math                                     # conferir se um numero é valido
import os 
import unicodedata                                       # ler as variáveis do .env
from dotenv import load_dotenv                  # lê o arquivo .env
from flask import Flask, flash, redirect, render_template, request, url_for       # Flask = o app | render_template = abre um HTML da pasta templates/
from postgrest.exceptions import APIError       # erro que o supabase devolve
from supabase import create_client              # cria a conexão com o Supabase
from datetime import date

# ============================================================
# 1) CONEXÃO COM O SUPABASE
# O arquivo .env (na pasta do projeto) precisa ter:
#     SUPABASE_URL=https://SEU-PROJETO.supabase.co
#     SUPABASE_KEY=sua-chave-aqui        (Supabase -> Project Settings -> API)
# Se aparecer KeyError: falta uma dessas linhas no .env. Nunca escreva a chave no código.
# ============================================================
load_dotenv()                                                               # carrega o .env
app = Flask(__name__)    
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "troque-esta-chave")    # necessário para o flash() funcionar                                                   # cria o app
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
    return [{"id": l["id"],
            "nome": l["nome"],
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


# ---------- DESPESAS: consulta a tabela real "despesas" ----------
def listar_despesas():
    linhas = supabase.table("despesas").select("*").execute().data
    return [{"id": l["id"],
             "descricao": l["descricao"],
             "tipo": l["tipo"],
             "valor": float(l["valor"] or 0),
             "data": l.get("data") or (l.get("created_at") or "")[:10]}
            for l in linhas]


# ============================================================
# CADASTRO DE PRODUTO: regras para não duplicar nome + marca
# ============================================================

def chave(texto):
    """Prepara um texto para comparar: sem acentos, minúsculo e sem espaços sobrando."""
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(sem_acento.casefold().split())


def produto_ja_existe(nome, marca):
    """True se já existe um produto com esta combinação de nome + marca."""
    linhas = supabase.table("produtos_loja").select("nome, marca").execute().data
    alvo = (chave(nome), chave(marca))
    return any((chave(l["nome"]), chave(l["marca"])) == alvo for l in linhas)


def listar_sugestoes():
    """Valores que já existem no banco, para sugerir no formulário."""
    linhas = supabase.table("produtos_loja").select("categoria, marca, fornecedor").execute().data

    def sem_repetir(campo):
        return sorted({l[campo] for l in linhas if l[campo]})

    return {"categorias": sem_repetir("categoria"),
            "marcas": sem_repetir("marca"),
            "fornecedores": sem_repetir("fornecedor")}


def para_numero(texto):
    """Converte '19,90' ou '19.90' em número. Devolve None se não for número."""
    try:
        numero = float(str(texto).strip().replace(",", "."))
    except ValueError:
        return None
    return numero if math.isfinite(numero) else None          # recusa "nan" e "inf"


def validar_produto(f):
    """Confere o formulário. Devolve (dados_prontos_para_o_banco, lista_de_erros)."""
    dados = {
        "nome": f.get("nome", "").strip(),
        "marca": f.get("marca", "").strip(),
        "categoria": f.get("categoria", "").strip(),
        "fornecedor": f.get("fornecedor", "").strip(),
    }
    erros = []

    for campo, rotulo in (("nome", "o nome"), ("marca", "a marca"),
                          ("categoria", "a categoria"), ("fornecedor", "o fornecedor")):
        if not dados[campo]:
            erros.append(f"Informe {rotulo} do produto.")

    custo = para_numero(f.get("custo_compra"))
    insumos = para_numero(f.get("custo_embalagem_insumos"))
    preco = para_numero(f.get("preco_venda"))
    estoque = para_numero(f.get("quantidade_estoque"))

    if custo is None or custo < 0:
        erros.append("Custo de compra inválido.")
    if insumos is None or insumos < 0:
        erros.append("Custo de embalagem/insumos inválido.")
    if preco is None or preco <= 0:
        erros.append("O preço de venda precisa ser maior que zero.")
    if estoque is None or estoque < 0 or estoque != int(estoque):
        erros.append("A quantidade em estoque precisa ser um número inteiro (0 ou mais).")

    if not erros:
        dados.update(custo_compra=custo, custo_embalagem_insumos=insumos,
                     preco_venda=preco, quantidade_estoque=int(estoque))
    return dados, erros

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

# ---------- CADASTRAR PRODUTO  ->  "/produtos/novo"  ->  templates/novo_produto.html ----------
@app.route("/produtos/novo", methods=["GET", "POST"])
def novo_produto():
    valores, erros = {}, []                          # valores = o que a pessoa digitou (para não perder se der erro)

    if request.method == "POST":
        valores = request.form
        dados, erros = validar_produto(request.form)         # 1) campos preenchidos e números válidos?

        if not erros and produto_ja_existe(dados["nome"], dados["marca"]):   # 2) já existe nome + marca?
            erros.append(f'O produto "{dados["nome"]}" da marca "{dados["marca"]}" já está cadastrado.')

        if not erros:                                                        # 3) tudo certo: salva no banco
            try:
                supabase.table("produtos_loja").insert(dados).execute()
            except APIError as e:
                if getattr(e, "code", None) == "23505" or "23505" in str(e):   # 23505 = o banco recusou duplicado
                    erros.append(f'O produto "{dados["nome"]}" da marca "{dados["marca"]}" já está cadastrado.')
                else:
                    erros.append("Não foi possível salvar: " + str(getattr(e, "message", e)))
            else:
                flash(f'Produto "{dados["nome"]}" ({dados["marca"]}) cadastrado com sucesso!')
                return redirect(url_for("produtos"))                         # volta para a lista

    return render_template("novo_produto.html", valores=valores, erros=erros, **listar_sugestoes())

# ---------- VENDAS  ->  "/vendas"  ->  templates/vendas.html ----------
@app.route("/vendas")
def vendas():
    lista = listar_vendas()
    total = sum(v["quantidade"] * v["preco"] for v in lista)                # soma de todas as vendas
    return render_template("vendas.html", vendas=lista, total=total)


# ---------- FINANCEIRO  ->  "/financeiro"  ->  templates/financeiro.html ----------
@app.route("/financeiro")
def financeiro():

    # Busca as vendas e despesas
    vendas_lista = listar_vendas()
    despesas_lista = listar_despesas()

    # Calcula os valores financeiros
    receita = sum(
        v["quantidade"] * v["preco"]
        for v in vendas_lista
    )

    custos = sum(
        v["quantidade"] * v["custo"]
        for v in vendas_lista
    )

    despesas = sum(
        d["valor"]
        for d in despesas_lista
    )

    # Prepara os dados dos últimos 12 meses
    historico = gerar_historico_financeiro(
        vendas_lista,
        despesas_lista
    )

    # Envia todas as informações para o HTML
    return render_template(
        "financeiro.html",
        receita=receita,
        custos=custos,
        despesas=despesas,
        resultado=receita - custos - despesas,
        lista_despesas=despesas_lista,
        historico=historico
    )

# ---------- GRÁFICO FINANCEIRO: soma os valores de cada mês ----------
def gerar_historico_financeiro(vendas_lista, despesas_lista):
    # Monta os últimos 12 meses, incluindo o mês atual.
    hoje = date.today()
    primeiro_mes = date(hoje.year, hoje.month, 1)
    meses = []
    for deslocamento in range(11, -1, -1):
        ano = primeiro_mes.year
        mes = primeiro_mes.month - deslocamento
        while mes <= 0:
            mes += 12
            ano -= 1
        meses.append(date(ano, mes, 1))

    # Cria um espaço com zero para cada indicador em cada mês.
    historico = {
        mes.strftime("%Y-%m"): {"receita": 0, "custos": 0, "despesas": 0}
        for mes in meses
    }

    # Soma vendas no mês da data da venda.
    for venda in vendas_lista:
        try:
            mes = date.fromisoformat(venda["data"]).strftime("%Y-%m")
            if mes in historico:
                historico[mes]["receita"] += venda["quantidade"] * venda["preco"]
                historico[mes]["custos"] += venda["quantidade"] * venda["custo"]
        except (KeyError, TypeError, ValueError):
            # Se uma venda estiver sem data válida, ela não entra na série mensal.
            continue

    # Soma despesas no mês da data do lançamento.
    for despesa in despesas_lista:
        try:
            mes = date.fromisoformat(despesa["data"]).strftime("%Y-%m")
            if mes in historico:
                historico[mes]["despesas"] += despesa["valor"]
        except (KeyError, TypeError, ValueError):
            # Despesa sem data válida não pode ser atribuída a um mês.
            continue

    # Resultado mensal = receita - custos - despesas.
    return {
        "labels": [mes.strftime("%m/%Y") for mes in meses],
        "receita": [round(historico[mes.strftime("%Y-%m")]["receita"], 2) for mes in meses],
        "custos": [round(historico[mes.strftime("%Y-%m")]["custos"], 2) for mes in meses],
        "despesas": [round(historico[mes.strftime("%Y-%m")]["despesas"], 2) for mes in meses],
        "resultado": [
            round(
                historico[mes.strftime("%Y-%m")]["receita"]
                - historico[mes.strftime("%Y-%m")]["custos"]
                - historico[mes.strftime("%Y-%m")]["despesas"], 2
            )
            for mes in meses
        ],
    }

    # ============================================================
# 4) HISTÓRICO FINANCEIRO PARA O GRÁFICO
# ============================================================

def gerar_historico_financeiro(vendas_lista, despesas_lista):

    # Identifica o mês e o ano atuais
    hoje = date.today()

    primeiro_mes = date(hoje.year, hoje.month, 1)

    # Cria uma lista com os últimos 12 meses
    meses = []

    for deslocamento in range(11, -1, -1):

        ano = primeiro_mes.year
        mes = primeiro_mes.month - deslocamento

        while mes <= 0:
            mes += 12
            ano -= 1

        meses.append(date(ano, mes, 1))

    # Cria os valores iniciais de cada mês
    historico = {

        mes.strftime("%Y-%m"): {
            "receita": 0,
            "custos": 0,
            "despesas": 0
        }

        for mes in meses
    }

    # Calcula receitas e custos das vendas
    for venda in vendas_lista:

        try:

            mes = date.fromisoformat(
                venda["data"]
            ).strftime("%Y-%m")

            if mes in historico:

                historico[mes]["receita"] += (
                    venda["quantidade"] * venda["preco"]
                )

                historico[mes]["custos"] += (
                    venda["quantidade"] * venda["custo"]
                )

        except (KeyError, TypeError, ValueError):
            continue

    # Calcula as despesas de cada mês
    for despesa in despesas_lista:

        try:

            mes = date.fromisoformat(
                despesa["data"]
            ).strftime("%Y-%m")

            if mes in historico:

                historico[mes]["despesas"] += despesa["valor"]

        except (KeyError, TypeError, ValueError):
            continue

    # Organiza os dados para enviar ao gráfico
    return {

        "labels": [
            mes.strftime("%m/%Y")
            for mes in meses
        ],

        "receita": [
            round(historico[mes.strftime("%Y-%m")]["receita"], 2)
            for mes in meses
        ],

        "custos": [
            round(historico[mes.strftime("%Y-%m")]["custos"], 2)
            for mes in meses
        ],

        "despesas": [
            round(historico[mes.strftime("%Y-%m")]["despesas"], 2)
            for mes in meses
        ],

        "resultado": [
            round(
                historico[mes.strftime("%Y-%m")]["receita"]
                - historico[mes.strftime("%Y-%m")]["custos"]
                - historico[mes.strftime("%Y-%m")]["despesas"],
                2
            )
            for mes in meses
        ]

    }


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


# ---------- EDITAR ESTOQUE  ->  "/produtos/<id>/estoque"  (POST, sem página própria) ----------
# Define a NOVA QUANTIDADE TOTAL: se tem 10 e você digita 7, o estoque passa a ser 7.
@app.route("/produtos/<int:produto_id>/estoque", methods=["POST"])
def atualizar_estoque(produto_id):
    voltar = url_for("produtos") + f"#produto-{produto_id}"          # volta para a mesma linha da tabela
    quantidade = para_numero(request.form.get("quantidade"))

    if quantidade is None or quantidade < 0 or quantidade != int(quantidade):
        flash("A quantidade precisa ser um número inteiro (0 ou mais).", "erro")
        return redirect(voltar)

    try:
        resposta = (supabase.table("produtos_loja")
                    .update({"quantidade_estoque": int(quantidade)})
                    .eq("id", produto_id)
                    .execute())
    except APIError as e:
        flash("Não foi possível atualizar: " + str(getattr(e, "message", e)), "erro")
        return redirect(voltar)

    if not resposta.data:
        flash("Não foi possível atualizar (produto não encontrado ou sem permissão de alteração no banco).", "erro")
    else:
        produto = resposta.data[0]
        flash(f'Estoque de "{produto["nome"]}" ({produto["marca"]}) atualizado para {int(quantidade)} un.')
    return redirect(voltar)

# ---------- ADICIONAR DESPESAS ----------
@app.route("/adicionar_despesa", methods=["POST"])
def adicionar_despesa():
    descricao = request.form.get("descricao", "").strip()
    tipo = request.form.get("tipo", "")
    if not descricao or tipo not in ["Fixa", "Variável"]:
        return redirect("/financeiro")
    try:
        valor = float(request.form.get("valor", ""))
    except ValueError:
        return redirect("/financeiro")
    if valor < 0 or not math.isfinite(valor):
        return redirect("/financeiro")
    supabase.table("despesas").insert({
        "descricao": descricao, "tipo": tipo, "valor": valor
    }).execute()
    return redirect("/financeiro")


# ---------- EXCLUIR DESPESAS ----------
@app.route("/excluir_despesa", methods=["POST"])
def excluir_despesa():
    try:
        id_despesa = int(request.form.get("id"))
    except (ValueError, TypeError):
        return redirect("/financeiro")
    if id_despesa <= 0 or id_despesa > 9223372036854775807:
        return redirect("/financeiro")
    supabase.table("despesas").delete().eq("id", id_despesa).execute()
    return redirect("/financeiro")


# ---------- INÍCIO DO SERVIDOR ----------
if __name__ == "__main__":
    app.run(debug=True)                      # debug=True só para estudar. NUNCA em produção
