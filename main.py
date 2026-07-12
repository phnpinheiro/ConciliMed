# main.py - API ConciliMed
# Para executar: fastapi dev main.py
# Depois acesse: http://127.0.0.1:8000/docs

"""
API ConciliMed

Esta API tem como objetivo realizar a conciliação médica entre os
valores cobrados pelos prestadores de serviço e uma tabela de referência de
procedimentos médicos. É uma aplicação auto-contida, utilizando banco de dados
em memória, pronta para ser executada com 'fastapi dev main.py'.
"""

# ---------------------------------------------------------------------------
# IMPORTAÇÕS
# ---------------------------------------------------------------------------
# Importamos os tipos e funcionalidades necessárias do FastAPI e do Pydantic.
from datetime import date
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# MODELOS PYDANTIC
# ---------------------------------------------------------------------------
# Os modelos Pydantic definem a estrutura (schema) dos dados que trafegam pela
# API, garantindo validação automática de tipos e regras de negócio básicas.

class Procedimento(BaseModel):
    """Representa um procedimento médico cobrado em um atendimento."""

    codigo: str = Field(..., description="Código do procedimento na tabela de referência")
    descricao: str = Field(..., description="Descrição do procedimento")
    valor_cobrado: float = Field(..., gt=0, description="Valor cobrado pelo procedimento (deve ser > 0)")


class Atendimento(BaseModel):
    """Representa um atendimento médico com um ou mais procedimentos."""

    id: Optional[int] = Field(None, description="Identificador único do atendimento")
    paciente: str = Field(..., description="Nome do paciente")
    plano: str = Field(..., description="Nome do plano de saúde")
    data_atendimento: date = Field(..., description="Data do atendimento (AAAA-MM-DD)")
    procedimentos: List[Procedimento] = Field(
        ..., min_items=1, description="Lista de procedimentos (mínimo 1)"
    )


class GlosaItem(BaseModel):
    """Representa uma glosa (diferença) encontrada em um procedimento."""

    codigo_procedimento: str = Field(..., description="Código do procedimento com glosa")
    descricao_procedimento: str = Field(..., description="Descrição do procedimento")
    valor_cobrado: float = Field(..., description="Valor cobrado pelo prestador")
    valor_referencia: float = Field(..., description="Valor de referência da tabela")
    diferenca: float = Field(..., description="Diferença entre valor cobrado e referência")
    tipo: str = Field(..., description="Tipo da glosa: 'acima' ou 'abaixo'")


class ResultadoConciliacao(BaseModel):
    """Resultado da conciliação de um atendimento."""

    atendimento_id: int = Field(..., description="Identificador do atendimento")
    paciente: str = Field(..., description="Nome do paciente")
    plano: str = Field(..., description="Plano de saúde")
    total_cobrado: float = Field(..., description="Soma dos valores cobrados")
    total_referencia: float = Field(..., description="Soma dos valores de referência")
    diferenca_total: float = Field(..., description="Diferença total entre cobrado e referência")
    glosas: List[GlosaItem] = Field(..., description="Lista de glosas encontradas")
    status: str = Field(..., description="Status da conciliação: 'ok' ou 'com_glosa'")


# ---------------------------------------------------------------------------
# BASE DE DADOS EM MEMÓRIA
# ---------------------------------------------------------------------------
# Como a aplicação é auto-contida, utilizamos uma lista em memória para armazenar
# os atendimentos e um contador simples para gerar identificadores únicos.

DB_ATENDIMENTOS: List[Atendimento] = []
_contador_id: int = 0


# Tabela de referência (DE/PARA) com 8 procedimentos médicos.
# A chave é o código do procedimento e o valor é o preço de referência.
TABELA_REFERENCIA: dict = {
    "10101010": {"descricao": "Consulta em consultório", "valor": 120.00},
    "10101020": {"descricao": "Consulta de urgência", "valor": 180.00},
    "20101010": {"descricao": "Eletrocardiograma", "valor": 90.00},
    "20201010": {"descricao": "Raio-X tórax", "valor": 75.00},
    "20902112": {"descricao": "Ressonância magnética", "valor": 450.00},
    "20902110": {"descricao": "Tomografia", "valor": 350.00},
    "40301015": {"descricao": "Hemograma completo", "valor": 40.00},
    "40901112": {"descricao": "Ultrassonografia abdômen", "valor": 180.00},
}


# ---------------------------------------------------------------------------
# FUNÇÕES AUXILIARES
# ---------------------------------------------------------------------------

def _proximo_id() -> int:
    """Gera o próximo identificador único de atendimento.

    Returns:
        int: Novo identificador incremental.
    """
    global _contador_id
    _contador_id += 1
    return _contador_id


def _seed_inicial() -> None:
    """Insere atendimentos de exemplo ao iniciar a aplicação.

    Estes dados servem para demonstrar o funcionamento da conciliação assim
    que a API é iniciada, sem necessidade de cadastro manual.
    """
    exemplos = [
        Atendimento(
            paciente="Maria Aparecida Santos",
            plano="Unimed",
            data_atendimento=date(2026, 6, 15),
            procedimentos=[
                Procedimento(codigo="10101010", descricao="Consulta em consultório", valor_cobrado=150.00),
                Procedimento(codigo="20201010", descricao="Raio-X tórax", valor_cobrado=90.00),
            ],
        ),
        Atendimento(
            paciente="João Batista Oliveira",
            plano="Bradesco Saúde",
            data_atendimento=date(2026, 6, 15),
            procedimentos=[
                Procedimento(codigo="20902112", descricao="Ressonância magnética", valor_cobrado=500.00),
            ],
        ),
        Atendimento(
            paciente="Lucia Helena Costa",
            plano="Amil",
            data_atendimento=date(2026, 6, 16),
            procedimentos=[
                Procedimento(codigo="20101010", descricao="Eletrocardiograma", valor_cobrado=90.00),
            ],
        ),
    ]

    for atendimento in exemplos:
        atendimento.id = _proximo_id()
        DB_ATENDIMENTOS.append(atendimento)


# ---------------------------------------------------------------------------
# CONFIGURAÇÃO DA APLICAÇÃO FASTAPI
# ---------------------------------------------------------------------------

app = FastAPI(
    title="ConciliMed - API de Conciliação Médica",
    description="API para captura e conciliação de procedimentos médicos (DE/PARA)",
    version="1.0.0",
)


@app.on_event("startup")
def _startup() -> None:
    """Evento executado na inicialização da aplicação.

    Responsável por popular a base em memória com dados de exemplo.
    """
    _seed_inicial()


# ---------------------------------------------------------------------------
# ENDPOINTS
# ---------------------------------------------------------------------------

@app.get("/")
def root() -> dict:
    """Retorna o status atual da API.

    Returns:
        dict: Status da aplicação e versão.
    """
    return {
        "status": "online",
        "aplicacao": "ConciliMed",
        "versao": "1.0.0",
        "endpoints": [
            "POST /atendimentos",
            "GET /atendimentos",
            "GET /conciliacao",
        ],
    }


@app.post("/atendimentos", status_code=201, response_model=Atendimento)
def criar_atendimento(atendimento: Atendimento) -> Atendimento:
    """Registra um novo atendimento na base em memória.

    Args:
        atendimento (Atendimento): Dados do atendimento a ser registrado.

    Returns:
        Atendimento: Atendimento persistido com ID gerado.
    """
    atendimento.id = _proximo_id()
    DB_ATENDIMENTOS.append(atendimento)
    return atendimento


@app.get("/atendimentos", response_model=List[Atendimento])
def listar_atendimentos() -> List[Atendimento]:
    """Lista todos os atendimentos registrados.

    Returns:
        List[Atendimento]: Lista de atendimentos em memória.
    """
    return DB_ATENDIMENTOS


@app.get("/conciliacao", response_model=List[ResultadoConciliacao])
def conciliar() -> List[ResultadoConciliacao]:
    """Realiza o DE/PARA de conciliação para todos os atendimentos.

    Para cada procedimento, compara o valor cobrado com o valor de referência
    da TABELA_REFERENCIA. Quando o código não é encontrado, considera o valor
    de referência como 0 e registra uma glosa. A diferença é calculada como:
        diferenca = valor_cobrado - valor_referencia
    Se a diferença absoluta for maior que 0.001, uma glosa é registrada com
    tipo 'acima' (cobrado maior que referência) ou 'abaixo' (cobrado menor).

    Returns:
        List[ResultadoConciliacao]: Resultado da conciliação por atendimento.
    """
    if not DB_ATENDIMENTOS:
        raise HTTPException(status_code=404, detail="Nenhum atendimento encontrado para conciliação.")

    resultados: List[ResultadoConciliacao] = []

    for atendimento in DB_ATENDIMENTOS:
        glosas: List[GlosaItem] = []
        total_cobrado = 0.0
        total_referencia = 0.0

        for procedimento in atendimento.procedimentos:
            total_cobrado += procedimento.valor_cobrado

            # Busca o procedimento na tabela de referência (DE/PARA)
            ref = TABELA_REFERENCIA.get(procedimento.codigo)
            if ref is None:
                # Código não encontrado: referência 0 e descrição original
                valor_ref = 0.0
                descricao_ref = procedimento.descricao
            else:
                valor_ref = ref["valor"]
                descricao_ref = ref["descricao"]

            total_referencia += valor_ref
            diferenca = procedimento.valor_cobrado - valor_ref

            # Registra glosa quando a diferença for significativa
            if abs(diferenca) > 0.001:
                tipo = "acima" if diferenca > 0 else "abaixo"
                glosas.append(
                    GlosaItem(
                        codigo_procedimento=procedimento.codigo,
                        descricao_procedimento=descricao_ref,
                        valor_cobrado=procedimento.valor_cobrado,
                        valor_referencia=valor_ref,
                        diferenca=diferenca,
                        tipo=tipo,
                    )
                )

        diferenca_total = total_cobrado - total_referencia
        status = "ok" if not glosas else "com_glosa"

        resultados.append(
            ResultadoConciliacao(
                atendimento_id=atendimento.id,
                paciente=atendimento.paciente,
                plano=atendimento.plano,
                total_cobrado=round(total_cobrado, 2),
                total_referencia=round(total_referencia, 2),
                diferenca_total=round(diferenca_total, 2),
                glosas=glosas,
                status=status,
            )
        )

    return resultados