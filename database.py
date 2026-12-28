# ============================================================
# database.py  ->  TUDO QUE CONVERSA COM O BANCO (Supabase)
#
# O app.py NÃO fala com o Supabase direto: ele chama as funções daqui.
#   No app.py:   import database
#                lista = database.listar_produtos()
#
# MAPA  (Ctrl+F por "TABELA:" para pular entre as seções)
#   0. CONEXÃO                    abre a conexão com o Supabase
#   1. TABELA: produtos_loja      produtos
#   2. TABELA: vendas             (ainda não existe: dados de EXEMPLO)
#   3. TABELA: clientes_loja      clientes
#   4. TABELA: despesas           despesas
#
# Dentro de cada tabela:
#   BUSCAR  = só lê          (listar_..., buscar_..., filtrar_...)
#   GRAVAR  = muda o banco   (inserir_..., alterar_..., apagar_...)
#
# Como ler uma consulta do Supabase:
#   supabase.table("despesas")     qual tabela
#     .select("*")                 LER   ("*" = todas as colunas)
#     .insert(dados)               CRIAR uma linha
#     .update(dados)               ALTERAR
#     .delete()                    APAGAR
#     .eq("id", 7)                 só a linha com id = 7  (SEMPRE use junto com update e delete)
#     .order("nome")               em ordem
#     .execute().data              faz a consulta e devolve a lista de linhas
#
# Se o banco recusar algo, ele levanta um APIError. Quem trata o erro e avisa o usuário é o app.py.
# ============================================================
import os
import unicodedata

from dotenv import load_dotenv
from supabase import create_client




# ############################################################
# 0. CONEXÃO
# ############################################################

# O .env precisa ter: SUPABASE_URL e SUPABASE_KEY.
# Se aparecer KeyError, falta uma dessas linhas. Nunca escreva a chave no código.
load_dotenv()
supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])




# ############################################################
# 1. TABELA: produtos_loja
# Usada nas páginas Produtos e Novo produto.
# ############################################################


# ---------- BUSCAR ----------
ESTOQUE_MINIMO = 5     # até esta quantidade o produto aparece como "Repor"

def listar_produtos():
    linhas = supabase.table("produtos_loja").select("*").order("nome").execute().data
    # "or 0" evita erro quando a coluna está vazia (NULL)
    return [{"id": l["id"],
             "nome": l["nome"],
             "marca": l["marca"],
             "categoria": l["categoria"] or "Sem categoria",
             "custo": (l["custo_compra"] or 0) + (l["custo_embalagem_insumos"] or 0),
             "preco": l["preco_venda"] or 0,
             "estoque": l["quantidade_estoque"] or 0,
             "minimo": ESTOQUE_MINIMO}
            for l in linhas]


def buscar_produto(produto_id):
    """Devolve a linha do banco com este id, ou None se não existir."""
    linhas = supabase.table("produtos_loja").select("*").eq("id", produto_id).limit(1).execute().data
    return linhas[0] if linhas else None


def listar_sugestoes():
    """Valores que já existem no banco (as listinhas que aparecem ao digitar)."""
    linhas = supabase.table("produtos_loja").select("categoria, marca, fornecedor").execute().data
    def sem_repetir(campo):
        return sorted({l[campo] for l in linhas if l[campo]})
    return {"categorias": sem_repetir("categoria"),
            "marcas": sem_repetir("marca"),
            "fornecedores": sem_repetir("fornecedor")}


# ---------- BUSCAR: comparar textos (pesquisa e produto repetido) ----------
def chave(texto):
    """Prepara um texto para comparar na busca: sem acento, minúsculo e com espaços normalizados."""
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(sem_acento.casefold().split())


def filtrar_produtos(lista, busca="", categoria=""):
    """Devolve os produtos que contêm o texto no nome e (se escolhida) são da categoria."""
    termo = chave(busca)                  # "" = não filtra pelo nome
    cat = chave(categoria)                # "" = todas as categorias
    return [p for p in lista
            if (not termo or termo in chave(p["nome"]))
            and (not cat or chave(p["categoria"]) == cat)]


def produto_ja_existe(nome, marca, ignorar_id=None):
    """True se já existe um produto com esta combinação de nome + marca.
    ignorar_id = ao EDITAR, o próprio produto não conta como repetido."""
    linhas = supabase.table("produtos_loja").select("id, nome, marca").execute().data
    alvo = (chave(nome), chave(marca))
    return any((chave(l["nome"]), chave(l["marca"])) == alvo and l["id"] != ignorar_id for l in linhas)


# ---------- GRAVAR ----------
def inserir_produto(dados):
    """Cria um produto. dados = o que validar_produto() (app.py) devolveu."""
    supabase.table("produtos_loja").insert(dados).execute()


def alterar_produto(produto_id, dados):
    """Muda só as colunas que estão em dados. Devolve o produto já alterado, ou None se nada mudou.
    Exemplo:  alterar_produto(3, {"quantidade_estoque": 7})"""
    linhas = supabase.table("produtos_loja").update(dados).eq("id", produto_id).execute().data
    return linhas[0] if linhas else None


def apagar_produto(produto_id):
    """Apaga o produto. Devolve o produto apagado, ou None se nada foi apagado."""
    linhas = supabase.table("produtos_loja").delete().eq("id", produto_id).execute().data
    return linhas[0] if linhas else None




# ############################################################
# 2. TABELA: vendas  (AINDA NÃO EXISTE)
# Usada nas páginas Vendas e Financeiro.
# ############################################################

# ---------- BUSCAR ----------
# ATENÇÃO: dados de EXEMPLO. Enquanto não mudar, Receita, Custos e gráfico do Financeiro NÃO são reais.
# TODO (equipe): quando existir a tabela de vendas, busque como em listar_produtos(), com as chaves:
#                data, cliente, produto, quantidade, preco, custo
def listar_vendas():
    return [
        {"data": "2026-12-03", "cliente": "Carla",  "produto": "Essência Floral 50ml",     "quantidade": 2, "preco": 129.90, "custo": 70.00},
        {"data": "2026-12-08", "cliente": "Bruno",  "produto": "Perfume Amadeirado 100ml", "quantidade": 1, "preco": 189.90, "custo": 95.00},
        {"data": "2026-12-12", "cliente": "Marina", "produto": "Sabonete Artesanal",       "quantidade": 5, "preco": 14.90,  "custo": 6.50},
    ]




# ############################################################
# 3. TABELA: clientes_loja
# Usada no formulário da página Vendas.
# ############################################################

# ---------- GRAVAR ----------
def inserir_cliente(dados):
    """Cria um cliente. Campo com None fica vazio (NULL) no banco."""
    supabase.table("clientes_loja").insert(dados).execute()




# ############################################################
# 4. TABELA: despesas
# Usada na página Financeiro.
# ############################################################

# ---------- BUSCAR ----------
def listar_despesas():
    linhas = supabase.table("despesas").select("*").order("id", desc=True).execute().data   # mais nova primeiro
    return [{"id": l["id"],
             "descricao": l["descricao"],
             "tipo": l["tipo"],
             "valor": float(l["valor"] or 0),
             "data": l.get("data") or (l.get("created_at") or "")[:10]}   # sem coluna de data: usa created_at
            for l in linhas]


# ---------- GRAVAR ----------
def inserir_despesa(dados):
    """Cria uma despesa. dados = {"descricao": ..., "tipo": ..., "valor": ...}"""
    supabase.table("despesas").insert(dados).execute()


def apagar_despesa(despesa_id):
    """Apaga a despesa. Devolve a despesa apagada, ou None se nada foi apagado."""
    linhas = supabase.table("despesas").delete().eq("id", despesa_id).execute().data
    return linhas[0] if linhas else None
