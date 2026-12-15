"""
banco.py - Acesso ao banco de dados (Supabase, via biblioteca supabase-py).

Todo o acesso ao banco do projeto fica aqui. O app.py só chama as funções
abaixo, sem precisar saber como a conexão é feita.

Requisitos:
    python -m pip install supabase python-dotenv

Variáveis de ambiente (arquivo .env na raiz do projeto):
    SUPABASE_URL=https://SEU-PROJETO.supabase.co
    SUPABASE_KEY=sb_publishable_...
"""

import os

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv()

TABELA = "produtos_loja"

# Colunas que podem ser gravadas (id é gerado pelo banco).
COLUNAS = (
    "nome",
    "categoria",
    "custo_compra",
    "custo_embalagem_insumos",
    "preco_venda",
    "quantidade_estoque",
    "fornecedor",
)

CAMPOS_DECIMAIS = ("custo_compra", "custo_embalagem_insumos", "preco_venda")
CAMPOS_INTEIROS = ("quantidade_estoque",)

_cliente = None


# ---------------------------------------------------------------------------
# Conexão
# ---------------------------------------------------------------------------
def conectar() -> Client:
    """Cria o cliente do Supabase uma única vez e reaproveita nas chamadas."""
    global _cliente
    if _cliente is None:
        url = os.environ.get("SUPABASE_URL")
        chave = os.environ.get("SUPABASE_KEY")
        if not url or not chave:
            raise RuntimeError(
                "SUPABASE_URL e/ou SUPABASE_KEY não definidas. "
                "Crie o arquivo .env na raiz do projeto."
            )
        _cliente = create_client(url, chave)
    return _cliente


def _tabela():
    return conectar().table(TABELA)


def _normalizar(dados):
    """Converte textos de formulário em número (aceita '19,90' e '19.90')."""
    resultado = dict(dados)
    for campo in CAMPOS_DECIMAIS:
        if campo in resultado:
            valor = resultado[campo]
            if isinstance(valor, str):
                valor = valor.replace(",", ".")
            resultado[campo] = float(valor)
    for campo in CAMPOS_INTEIROS:
        if campo in resultado:
            resultado[campo] = int(resultado[campo])
    return resultado


# ---------------------------------------------------------------------------
# Consultas
# ---------------------------------------------------------------------------
def listar_produtos(categoria=None, busca=None):
    """
    Retorna uma lista de dicionários com os produtos.
    Filtros opcionais: categoria (igual) e busca (parte do nome).
    """
    consulta = _tabela().select("*")
    if categoria:
        consulta = consulta.eq("categoria", categoria)
    if busca:
        consulta = consulta.ilike("nome", f"%{busca}%")
    return consulta.order("nome").execute().data


def buscar_produto(produto_id):
    """Retorna um produto (dict) pelo id, ou None se não existir."""
    dados = _tabela().select("*").eq("id", produto_id).limit(1).execute().data
    return dados[0] if dados else None


def listar_categorias():
    """Retorna a lista de categorias existentes (para filtros e formulários)."""
    linhas = _tabela().select("categoria").execute().data
    return sorted({linha["categoria"] for linha in linhas})


# ---------------------------------------------------------------------------
# Alterações
# ---------------------------------------------------------------------------
def criar_produto(dados):
    """
    Insere um produto. 'dados' é um dict com todas as COLUNAS.
    Retorna o id do novo produto.
    """
    faltando = [c for c in COLUNAS if c not in dados]
    if faltando:
        raise ValueError(f"Campos obrigatórios ausentes: {', '.join(faltando)}")

    registro = _normalizar({c: dados[c] for c in COLUNAS})
    return _tabela().insert(registro).execute().data[0]["id"]


def atualizar_produto(produto_id, dados):
    """
    Atualiza só os campos enviados em 'dados'.
    Retorna True se o produto existia, False se não encontrou.
    """
    campos = _normalizar({c: dados[c] for c in COLUNAS if c in dados})
    if not campos:
        return False
    resposta = _tabela().update(campos).eq("id", produto_id).execute()
    return len(resposta.data) > 0


def excluir_produto(produto_id):
    """Remove o produto. Retorna True se removeu, False se não encontrou."""
    resposta = _tabela().delete().eq("id", produto_id).execute()
    return len(resposta.data) > 0


# ---------------------------------------------------------------------------
# Teste rápido: python banco.py
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    produtos = listar_produtos()
    print(f"{len(produtos)} produtos encontrados.")
    for p in produtos[:5]:
        print(f"- {p['nome']} | {p['categoria']} | R$ {p['preco_venda']}")