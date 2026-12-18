# ============================================================
# app.py  ->  BACKEND: conecta no Supabase, faz as contas e define as páginas
# Arquivos: app.py | .env (segredos, NUNCA no Git) | templates/ (produtos, novo_produto, vendas, financeiro .html) | static/main.css
# Como rodar: python app.py   (abra http://127.0.0.1:5000/)
#
# ESTE ARQUIVO ESTÁ DIVIDIDO POR PÁGINA HTML. Procure (Ctrl+F) por "Code of the page HTML":
#   # Code shared by all pages             -> conexão, configuração e ajudantes usados por várias páginas
#   # Code of the page HTML produtos       -> templates/produtos.html       (endereço "/")
#   # Code of the page HTML novo_produto   -> templates/novo_produto.html   (endereço "/produtos/novo")
#   # Code of the page HTML vendas         -> templates/vendas.html         (endereço "/vendas")
#   # Code of the page HTML financeiro     -> templates/financeiro.html     (endereço "/financeiro")
#   # Start the server                     -> liga o site
#
# Sobre o flash(): guarda uma mensagem que aparece na PRÓXIMA página aberta.
#   flash("texto", "sucesso") = caixa verde | flash("texto", "erro") = caixa vermelha
# ============================================================
import math                                     # math.isfinite: conferir se um número é válido
import os                                       # ler as variáveis do .env
import unicodedata                              # tirar acentos dos textos (para comparar nomes)
from datetime import date                       # datas (meses do gráfico)

from dotenv import load_dotenv                  # lê o arquivo .env
from flask import Flask, flash, redirect, render_template, request, url_for   # Flask = o app | render_template = abre um HTML da pasta templates/
from postgrest.exceptions import APIError       # erro que o Supabase devolve quando recusa algo
from supabase import create_client              # cria a conexão com o Supabase


# ############################################################
# Code shared by all pages
# (conexão com o banco, configuração e ajudantes que VÁRIAS páginas usam)
# ############################################################

# ---------- CONEXÃO COM O SUPABASE E CONFIGURAÇÃO DO FLASK ----------
# O arquivo .env (na pasta do projeto) precisa ter:
#     SUPABASE_URL=https://SEU-PROJETO.supabase.co
#     SUPABASE_KEY=sua-chave-aqui        (Supabase -> Project Settings -> API)
#     FLASK_SECRET_KEY=um-texto-grande-e-aleatorio
# Se aparecer KeyError: falta uma dessas linhas no .env. Nunca escreva a chave no código.
load_dotenv()                                                                      # carrega o .env
app = Flask(__name__)                                                              # cria o app
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "troque-esta-chave")           # necessário para o flash() funcionar
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])   # conexão (usada nas funções abaixo)


# ---------- FILTRO "brl": mostra dinheiro no formato brasileiro (usado em todas as páginas) ----------
# No HTML:  {{ preco|brl }}   ->   R$ 1.234,50
@app.template_filter("brl")
def brl(valor):
    texto = f"{float(valor or 0):,.2f}"                                     # 1234.5 -> "1,234.50"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")   # troca vírgula e ponto


# ---------- CONVERTER TEXTO EM NÚMERO (usado em produtos, novo_produto e financeiro) ----------
def para_numero(texto):
    """Converte '19,90' ou '19.90' em número. Devolve None se não for número."""
    try:
        numero = float(str(texto).strip().replace(",", "."))
    except ValueError:
        return None
    return numero if math.isfinite(numero) else None          # recusa "nan" e "inf"


# ---------- MENSAGEM DE ERRO DO BANCO (usado em todas as páginas que gravam algo) ----------
def mensagem_do_banco(erro):
    """Texto do erro que o Supabase devolveu, para mostrar na tela."""
    return str(getattr(erro, "message", None) or erro)







# ############################################################
# Code of the page HTML -----> PRODUTOS
# templates/produtos.html  ->  endereço "/"
# Lista de produtos, os 4 cartões do topo e o ajuste de estoque de cada linha
# ############################################################

ESTOQUE_MINIMO = 5          # até esta quantidade o produto aparece como "Repor" (a tabela não tem coluna de mínimo)


# ---------- DADOS: lê a tabela real "produtos_loja" (se o nome mudar, mude aqui) ----------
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


# ---------- PÁGINA PRODUTOS  ->  "/"  ->  templates/produtos.html ----------
@app.route("/")
def produtos():
    lista = listar_produtos()
    unidades = sum(p["estoque"] for p in lista)                             # soma do estoque de todos
    repor = sum(1 for p in lista if p["estoque"] <= p["minimo"])            # quantos estão no mínimo ou abaixo
    valor_estoque = sum(p["estoque"] * p["custo"] for p in lista)           # dinheiro parado no estoque
    return render_template("produtos.html", produtos=lista, unidades=unidades,
                           repor=repor, valor_estoque=valor_estoque)


# ---------- AJUSTAR ESTOQUE  ->  botão "Salvar" de cada linha da tabela (POST, sem página própria) ----------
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
                    .eq("id", produto_id)                              # só a linha com este id
                    .execute())
    except APIError as e:
        flash("Não foi possível atualizar: " + mensagem_do_banco(e), "erro")
        return redirect(voltar)

    if not resposta.data:                                              # nenhuma linha mudou
        flash("Não foi possível atualizar (produto não encontrado ou sem permissão de alteração no banco).", "erro")
    else:
        produto = resposta.data[0]
        flash(f'Estoque de "{produto["nome"]}" ({produto["marca"]}) atualizado para {int(quantidade)} un.', "sucesso")
    return redirect(voltar)




# ############################################################
# Code of the page HTML -----> NOVO PRODUTO
# templates/novo_produto.html  ->  endereço "/produtos/novo"
# Formulário de cadastro de produto: regras para não duplicar nome + marca e validação dos campos
# ############################################################

# ---------- COMPARAR TEXTOS (para achar produto repetido) ----------
def chave(texto):
    """Prepara um texto para comparar: sem acentos, minúsculo e sem espaços sobrando."""
    sem_acento = unicodedata.normalize("NFKD", texto or "")                      # separa a letra do acento
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))  # joga fora os acentos
    return " ".join(sem_acento.casefold().split())                              # minúsculo + 1 espaço entre palavras


def produto_ja_existe(nome, marca):
    """True se já existe um produto com esta combinação de nome + marca."""
    linhas = supabase.table("produtos_loja").select("nome, marca").execute().data
    alvo = (chave(nome), chave(marca))
    return any((chave(l["nome"]), chave(l["marca"])) == alvo for l in linhas)


# ---------- SUGESTÕES DO FORMULÁRIO (as listinhas que aparecem ao digitar) ----------
def listar_sugestoes():
    """Valores que já existem no banco, para sugerir no formulário de produto."""
    linhas = supabase.table("produtos_loja").select("categoria, marca, fornecedor").execute().data

    def sem_repetir(campo):                       # tira os vazios e os repetidos, em ordem alfabética
        return sorted({l[campo] for l in linhas if l[campo]})

    return {"categorias": sem_repetir("categoria"),
            "marcas": sem_repetir("marca"),
            "fornecedores": sem_repetir("fornecedor")}


# ---------- VALIDAÇÃO DO FORMULÁRIO ----------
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

    if not erros:                       # só junta os números se TUDO estiver certo (senão algum seria None)
        dados.update(custo_compra=custo, custo_embalagem_insumos=insumos,
                     preco_venda=preco, quantidade_estoque=int(estoque))
    return dados, erros


# ---------- PÁGINA CADASTRAR PRODUTO  ->  "/produtos/novo"  ->  templates/novo_produto.html ----------
# GET = mostra o formulário vazio | POST = recebe o formulário preenchido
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
                    erros.append("Não foi possível salvar: " + mensagem_do_banco(e))
            else:                                                            # "else" do try = não deu erro
                flash(f'Produto "{dados["nome"]}" ({dados["marca"]}) cadastrado com sucesso!', "sucesso")
                return redirect(url_for("produtos"))                         # volta para a lista

    return render_template("novo_produto.html", valores=valores, erros=erros, **listar_sugestoes())







# ############################################################
# Code of the page HTML -----> VENDAS
# templates/vendas.html  ->  endereço "/vendas"
# Tabela de vendas e formulário de cadastro de cliente
# ############################################################

# ---------- DADOS: vendas ainda com dados de EXEMPLO ----------
# ATENÇÃO: enquanto isto não mudar, a Receita, os Custos e o gráfico do Financeiro NÃO são reais.
# (a página financeiro também usa esta função)
# TODO (equipe): quando existir a tabela de vendas, troque o corpo desta função por uma consulta
# como a de listar_produtos(), convertendo para: data, cliente, produto, quantidade, preco, custo
def listar_vendas():
    return [
        {"data": "2026-12-03", "cliente": "Carla",  "produto": "Essência Floral 50ml",     "quantidade": 2, "preco": 129.90, "custo": 70.00},
        {"data": "2026-12-08", "cliente": "Bruno",  "produto": "Perfume Amadeirado 100ml", "quantidade": 1, "preco": 189.90, "custo": 95.00},
        {"data": "2026-12-12", "cliente": "Marina", "produto": "Sabonete Artesanal",       "quantidade": 5, "preco": 14.90,  "custo": 6.50},
    ]


# ---------- PÁGINA VENDAS  ->  "/vendas"  ->  templates/vendas.html ----------
@app.route("/vendas")
def vendas():
    lista = listar_vendas()
    total = sum(v["quantidade"] * v["preco"] for v in lista)                # soma de todas as vendas
    return render_template("vendas.html", vendas=lista, total=total)


# ---------- CADASTRAR CLIENTE  ->  formulário "Cadastrar cliente" (POST, sem página própria) ----------
@app.route("/clientes/cadastrar", methods=["POST"])
def cadastrar_cliente():
    # Lê os campos do formulário. .strip() tira espaços das pontas.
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
        flash("Nome e telefone são obrigatórios.", "erro")
        return redirect(url_for("vendas"))

    try:
        # "or None" = campo vazio vira NULL no banco (em vez de um texto vazio)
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
    except APIError as e:
        flash("Não foi possível cadastrar o cliente: " + mensagem_do_banco(e), "erro")
        return redirect(url_for("vendas"))

    flash(f'Cliente "{nome}" cadastrado com sucesso!', "sucesso")
    return redirect(url_for("vendas"))










# ############################################################
# Code of the page HTML  -----> FINANCEIRO 
# # templates/financeiro.html  ->  endereço "/financeiro"
# 4 cartões (receita, custos, despesas, resultado), gráfico dos 12 meses,
# e o formulário + tabela de despesas (adicionar e excluir)
# Usa também listar_vendas(), que está no bloco da página vendas.
# ############################################################

TIPOS_DESPESA = ["Fixa", "Variável"]  # tipos aceitos no formulário de despesa (os mesmos do <select> do financeiro.html)


# ---------- DADOS: lê a tabela real "despesas" ----------
def listar_despesas():
    # order("id", desc=True) = a despesa mais nova aparece primeiro na tabela
    linhas = supabase.table("despesas").select("*").order("id", desc=True).execute().data
    return [{"id": l["id"],
             "descricao": l["descricao"],
             "tipo": l["tipo"],
             "valor": float(l["valor"] or 0),
             # A tabela não tem coluna de data: usa o dia em que a despesa foi lançada (created_at)
             "data": l.get("data") or (l.get("created_at") or "")[:10]}
            for l in linhas]


# ---------- GRÁFICO: soma receita, custos e despesas de cada mês ----------
# Devolve 5 listas com 12 posições (uma por mês):
#   labels ("01/2026"...), receita, custos, despesas e resultado
def gerar_historico_financeiro(vendas_lista, despesas_lista):
    # Monta os últimos 12 meses, do mais antigo até o mês atual.
    hoje = date.today()
    meses = []
    for deslocamento in range(11, -1, -1):          # 11, 10, ..., 0 meses atrás
        ano = hoje.year
        mes = hoje.month - deslocamento
        while mes <= 0:                              # passou de janeiro: volta para o ano anterior
            mes += 12
            ano -= 1
        meses.append(date(ano, mes, 1))

    # Cria um espaço com zero para cada indicador em cada mês. Chave = "AAAA-MM".
    historico = {
        mes.strftime("%Y-%m"): {"receita": 0, "custos": 0, "despesas": 0}
        for mes in meses
    }

    # Soma vendas no mês da data da venda.
    for venda in vendas_lista:
        try:
            mes = date.fromisoformat(venda["data"][:10]).strftime("%Y-%m")
        except (KeyError, TypeError, ValueError):
            continue                                 # venda sem data válida não entra no gráfico
        if mes in historico:                         # fora dos últimos 12 meses também não entra
            historico[mes]["receita"] += venda["quantidade"] * venda["preco"]
            historico[mes]["custos"] += venda["quantidade"] * venda["custo"]

    # Soma despesas no mês da data do lançamento.
    for despesa in despesas_lista:
        try:
            mes = date.fromisoformat(despesa["data"][:10]).strftime("%Y-%m")
        except (KeyError, TypeError, ValueError):
            continue                                 # despesa sem data válida não entra no gráfico
        if mes in historico:
            historico[mes]["despesas"] += despesa["valor"]

    # Organiza do jeito que o gráfico (Chart.js) espera: uma lista para cada linha.
    chaves = [mes.strftime("%Y-%m") for mes in meses]
    return {
        "labels": [mes.strftime("%m/%Y") for mes in meses],
        "receita": [round(historico[c]["receita"], 2) for c in chaves],
        "custos": [round(historico[c]["custos"], 2) for c in chaves],
        "despesas": [round(historico[c]["despesas"], 2) for c in chaves],
        "resultado": [round(historico[c]["receita"] - historico[c]["custos"] - historico[c]["despesas"], 2)
                      for c in chaves],
    }


# ---------- PÁGINA FINANCEIRO  ->  "/financeiro"  ->  templates/financeiro.html ----------
@app.route("/financeiro")
def financeiro():
    # Busca as vendas e despesas
    vendas_lista = listar_vendas()               # função do bloco da página vendas
    despesas_lista = listar_despesas()

    # Calcula os valores dos 4 cartões
    receita = sum(v["quantidade"] * v["preco"] for v in vendas_lista)      # quanto entrou
    custos = sum(v["quantidade"] * v["custo"] for v in vendas_lista)       # quanto custou o que foi vendido
    despesas = sum(d["valor"] for d in despesas_lista)                     # internet, anúncios...

    # Envia todas as informações para o HTML
    return render_template(
        "financeiro.html",
        receita=receita,
        custos=custos,
        despesas=despesas,
        resultado=receita - custos - despesas,
        lista_despesas=despesas_lista,
        historico=gerar_historico_financeiro(vendas_lista, despesas_lista),   # dados do gráfico
    )


# ---------- ADICIONAR DESPESA  ->  formulário "Adicionar despesa" (POST) ----------
@app.route("/adicionar_despesa", methods=["POST"])
def adicionar_despesa():
    descricao = request.form.get("descricao", "").strip()
    tipo = request.form.get("tipo", "")
    valor = para_numero(request.form.get("valor"))          # aceita "19,90" e "19.90"

    # Confere os campos. Se algo estiver errado, avisa e volta para o Financeiro.
    if not descricao:
        flash("Informe a descrição da despesa.", "erro")
        return redirect(url_for("financeiro"))
    if tipo not in TIPOS_DESPESA:
        flash("Escolha o tipo da despesa (Fixa ou Variável).", "erro")
        return redirect(url_for("financeiro"))
    if valor is None or valor <= 0:
        flash("O valor da despesa precisa ser maior que zero.", "erro")
        return redirect(url_for("financeiro"))

    try:
        supabase.table("despesas").insert({
            "descricao": descricao, "tipo": tipo, "valor": round(valor, 2)
        }).execute()
    except APIError as e:
        flash("Não foi possível salvar a despesa: " + mensagem_do_banco(e), "erro")
        return redirect(url_for("financeiro"))

    flash(f'Despesa "{descricao}" adicionada.', "sucesso")
    return redirect(url_for("financeiro"))


# ---------- EXCLUIR DESPESA  ->  botão "Excluir" de cada linha da tabela (POST) ----------
@app.route("/excluir_despesa", methods=["POST"])
def excluir_despesa():
    try:
        id_despesa = int(request.form.get("id"))            # o id vem do campo escondido do formulário
    except (ValueError, TypeError):
        flash("Despesa inválida.", "erro")
        return redirect(url_for("financeiro"))

    try:
        resposta = supabase.table("despesas").delete().eq("id", id_despesa).execute()
    except APIError as e:
        flash("Não foi possível excluir: " + mensagem_do_banco(e), "erro")
        return redirect(url_for("financeiro"))

    if not resposta.data:                                     # nada foi apagado
        flash("Despesa não encontrada (ou sem permissão de exclusão no banco).", "erro")
    else:
        flash(f'Despesa "{resposta.data[0]["descricao"]}" excluída.', "sucesso")
    return redirect(url_for("financeiro"))


# ############################################################
# Start the server
# ############################################################
if __name__ == "__main__":
    # debug = recarrega sozinho ao salvar e mostra o erro completo no navegador.
    # Só liga se o .env tiver FLASK_DEBUG=1. NUNCA ligue em produção (o debug deixa rodar código pelo navegador).
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
