from decimal import Decimal

from flask import Flask, abort, render_template, request
from mysql.connector import Error

from conexao import consultar, consultar_um

app = Flask(__name__)


@app.route("/")
def inicio():
    return render_template("index.html")


@app.route("/sobre")
def sobre():
    return render_template("sobre.html")


@app.errorhandler(Error)
def erro_banco(error):
    """Qualquer erro do MySQL fora de um formulário cai aqui."""
    app.logger.error("falha mysql: %s", error)
    mensagem = (
        "Falha ao acessar o banco de dados, confira o .env e se o MySQL está ligado."
    )
    return render_template("erro.html", mensagem=mensagem), 500


@app.errorhandler(404)
def nao_encontrado(error):
    return render_template("erro.html", mensagem="Página ou registro não encontrado."), 404


@app.route("/produtos")
def produtos():
    busca = request.args.get("busca", "").strip()

    sql = """SELECT
            p.id_produto AS id,
            p.nome_produto AS produto,
            c.categoria,
            p.preco_unit AS preco
            FROM produtos AS p
            INNER JOIN categorias AS c
            ON c.id_categoria = p.id_categoria
            WHERE p.nome_produto LIKE %s
            ORDER BY p.nome_produto"""

    dados = consultar(sql, (f"%{busca}%",))
    return render_template("tabela.html", titulo="Produtos", dados=dados, busca=busca)


@app.route("/categorias")
def categorias():
    sql = """SELECT
    id_categoria AS id,
    categoria
    FROM categorias
    ORDER BY categoria"""
    return render_template("tabela.html", titulo="Categorias", dados=consultar(sql))


@app.route("/locais")
def locais():
    sql = """SELECT
        id_local AS id,
        cidade,
        estado,
        regiao
        FROM locais
        ORDER BY cidade, estado, regiao"""

    return render_template("tabela.html", titulo="Locais", dados=consultar(sql))


@app.route("/clientes")
def clientes():
    busca = request.args.get("busca", "").strip()

    sql = """SELECT id_cliente AS id, nome, sobrenome, email
    FROM clientes
    WHERE CONCAT(nome, ' ', sobrenome) LIKE %s
    ORDER BY nome, sobrenome"""

    dados = consultar(sql, (f"%{busca}%",))
    return render_template(
        "tabela.html",
        titulo="Clientes",
        dados=dados,
        busca=busca,
        vazio="Nenhum cliente com esse nome encontrado.",
    )


@app.route("/lojas")
def lojas():
    sql = """SELECT l.id_loja AS id, l.loja, loc.cidade, loc.estado
    FROM lojas AS l
    INNER JOIN locais AS loc
    ON loc.id_local = l.id_local
    ORDER BY l.loja"""

    return render_template("tabela.html", titulo="Lojas", dados=consultar(sql))


@app.route("/vendedores")
def vendedores():
    sql = """SELECT v.id_vendedor AS id, v.nome, v.email, l.loja
    FROM vendedores AS v
    INNER JOIN lojas AS l
    ON l.id_loja = v.id_loja
    ORDER BY v.nome"""

    return render_template(
        "tabela.html",
        titulo="Vendedores",
        dados=consultar(sql),
        vazio="Nenhum vendedor encontrado.",
    )


@app.route("/pedidos")
def pedidos():
    sql = """SELECT p.id_pedido AS id, p.data_pedido AS data,
    CONCAT(c.nome, ' ', c.sobrenome) AS cliente,
    l.loja, v.nome AS vendedor, s.descricao AS status,
    p.valor_total AS total, p.origem_registro AS origem
    FROM pedidos AS p
    INNER JOIN clientes AS c ON c.id_cliente = p.id_cliente
    INNER JOIN lojas AS l ON l.id_loja = p.id_loja
    INNER JOIN status_pedido AS s ON s.id_status = p.id_status
    LEFT JOIN vendedores AS v ON v.id_vendedor = p.id_vendedor
    ORDER BY p.id_pedido DESC
    LIMIT 100"""
    return render_template(
        "tabela.html",
        titulo="Pedidos (100 mais recentes)",
        dados=consultar(sql),
        detalhe="pedido_detalhe",
    )


@app.route("/pedidos/<int:ident>")
def pedido_detalhe(ident):
    pedido = consultar_um("""
        SELECT p.ID_Pedido, p.Data_Pedido, p.Valor_Total, p.Origem_Registro,
               CONCAT(c.Nome, ' ', c.Sobrenome) AS Cliente, l.Loja,
               v.Nome AS Vendedor, s.Descricao AS Status
        FROM pedidos AS p
        INNER JOIN clientes AS c ON c.ID_Cliente = p.ID_Cliente
        INNER JOIN lojas AS l ON l.ID_Loja = p.ID_Loja
        INNER JOIN status_pedido AS s ON s.ID_Status = p.ID_Status
        LEFT JOIN vendedores AS v ON v.ID_Vendedor = p.ID_Vendedor
        WHERE p.ID_Pedido = %s
    """, (ident,))
    if pedido is None:
        abort(404)
    itens = consultar("""
        SELECT pr.Nome_Produto AS Produto, i.Quantidade, i.Preco_Unit AS Preco,
               i.Desconto_Valor AS Desconto,
               i.Quantidade * i.Preco_Unit - i.Desconto_Valor + i.Ajuste_Valor AS Subtotal
        FROM itens_pedido AS i
        INNER JOIN produtos AS pr ON pr.ID_Produto = i.ID_Produto
        WHERE i.ID_Pedido = %s
        ORDER BY i.ID_Item
    """, (ident,))
    pagamentos = consultar("""
        SELECT pg.ID_Pagamento AS ID, f.Descricao AS Forma, s.Descricao AS Status,
               pg.Valor_Pagamento AS Valor, pg.Data_Pagamento AS Data
        FROM pagamentos AS pg
        INNER JOIN formas_pagamento AS f ON f.ID_Forma = pg.ID_Forma
        INNER JOIN status_pagamento AS s ON s.ID_Status = pg.ID_Status
        WHERE pg.ID_Pedido = %s
        ORDER BY pg.ID_Pagamento
    """, (ident,))
    soma_itens = sum((i["Subtotal"] or Decimal("0.00") for i in itens), Decimal("0.00"))
    return render_template("pedido.html", pedido=pedido, itens=itens,
                           pagamentos=pagamentos, soma_itens=soma_itens)


if __name__ == "__main__":
    app.run(debug=True)
