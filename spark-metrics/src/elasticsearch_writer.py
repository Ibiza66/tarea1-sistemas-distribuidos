import hashlib
import json
import time

from elasticsearch import Elasticsearch, helpers

from config import (
    ELASTICSEARCH_URL,
    ELASTICSEARCH_INDEX_PREFIX
)


def _generar_id(nombre_consulta, documento):
    """
    Genera un identificador estable para evitar duplicados
    entre distintas ejecuciones.
    """

    if nombre_consulta in {
        "consulta_1_estadisticas_equipo",
        "consulta_2_goles_equipo",
        "consulta_3_puntos_rendimiento"
    }:
        clave = {
            "equipo": documento.get("equipo"),
            "temporada": documento.get("temporada"),
            "competicion": documento.get("competicion")
        }

    elif nombre_consulta == "consulta_4_distribucion_resultados":
        clave = {
            "resultado": documento.get("resultado")
        }

    elif nombre_consulta == "consulta_5_promedio_goles":
        clave = {
            "consulta": "promedio_goles"
        }

    elif nombre_consulta == "consulta_6_partidos_por_periodo":
        clave = {
            "tipo_periodo": documento.get("tipo_periodo"),
            "periodo": documento.get("periodo")
        }

    elif nombre_consulta == "consulta_7_rendimiento_ofensivo":
        clave = {
            "equipo": documento.get("equipo")
        }

    elif nombre_consulta == "consulta_8_partidos_mas_goles":
        clave = {
            "match_id": documento.get("match_id"),
            "fecha": documento.get("fecha"),
            "equipo_local": documento.get("equipo_local"),
            "equipo_visitante": documento.get("equipo_visitante")
        }

    else:
        clave = documento

    contenido = json.dumps(
        clave,
        sort_keys=True,
        ensure_ascii=False,
        default=str
    )

    return hashlib.sha256(
        contenido.encode("utf-8")
    ).hexdigest()


def _nombre_indice(nombre_consulta):
    return f"{ELASTICSEARCH_INDEX_PREFIX}-{nombre_consulta}"


def _crear_indice(cliente, indice, nombre_consulta):
    """
    Crea el indice correspondiente.
    La consulta 6 requiere un mapping explicito para evitar
    que Elasticsearch interprete 'periodo' como una fecha.
    """

    if nombre_consulta == "consulta_6_partidos_por_periodo":
        cliente.indices.create(
            index=indice,
            mappings={
                "properties": {
                    "tipo_periodo": {
                        "type": "keyword"
                    },
                    "periodo": {
                        "type": "keyword"
                    },
                    "cantidad_partidos": {
                        "type": "integer"
                    },
                    "consulta": {
                        "type": "keyword"
                    }
                }
            }
        )
    else:
        cliente.indices.create(
            index=indice
        )


def guardar_resultados_elasticsearch(resultados):
    """
    Indexa en Elasticsearch los resultados de las ocho consultas.
    Cada consulta utiliza un indice independiente.
    """

    cliente = Elasticsearch(
        ELASTICSEARCH_URL
    )

    if not cliente.ping():
        raise ConnectionError(
            "No fue posible conectar con Elasticsearch."
        )

    inicio = time.perf_counter()
    total_documentos = 0

    for nombre_consulta, documentos in resultados.items():

        indice = _nombre_indice(
            nombre_consulta
        )

        # Cada ejecucion representa una fotografia actual
        # de los resultados generados por Spark.
        if cliente.indices.exists(index=indice):
            cliente.indices.delete(
                index=indice
            )

        _crear_indice(
            cliente,
            indice,
            nombre_consulta
        )

        acciones = []

        for documento in documentos:

            documento_es = dict(
                documento
            )

            documento_es["consulta"] = (
                nombre_consulta
            )

            acciones.append({
                "_index": indice,
                "_id": _generar_id(
                    nombre_consulta,
                    documento_es
                ),
                "_source": documento_es
            })

        if acciones:
            helpers.bulk(
                cliente,
                acciones,
                refresh=True
            )

            total_documentos += len(
                acciones
            )

            print(
                f"{indice}: "
                f"{len(acciones)} documentos indexados"
            )

    tiempo_total = (
        time.perf_counter() - inicio
    )

    print(
        "\n========== ELASTICSEARCH =========="
    )

    print(
        f"Documentos indexados: "
        f"{total_documentos}"
    )

    print(
        f"Tiempo total de indexacion: "
        f"{tiempo_total:.6f} s"
    )

    return {
        "documentos": total_documentos,
        "tiempo_segundos": tiempo_total
    }