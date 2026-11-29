from __future__ import annotations

import argparse

from vector_memory.db import connect


def main() -> None:
    parser = argparse.ArgumentParser(description="Cria busca vetorial quantizada aproximada")
    parser.add_argument("--preload", action="store_true", help="Carrega a quantização em RAM")
    parser.add_argument("--qbits", type=int, choices=(2, 3, 4), default=4)
    args = parser.parse_args()

    conn = connect()
    try:
        count = conn.execute("SELECT COUNT(*) FROM memory_chunks").fetchone()[0]
        if count == 0:
            raise SystemExit("Não há chunks indexados. Rode primeiro: python -m vector_memory.cli index .")
        encoded = conn.execute(
            "SELECT vector_quantize('memory_chunks', 'embedding', ?)",
            (f"qtype=TURBO,qbits={args.qbits}",),
        ).fetchone()[0]
        if encoded != count:
            raise RuntimeError(f"Quantização processou {encoded} de {count} vetores.")
        if args.preload:
            conn.execute("SELECT vector_quantize_preload('memory_chunks', 'embedding')").fetchone()
        with conn:
            conn.execute(
                "INSERT INTO memory_metadata(key, value) VALUES ('quantization_ready', 'true') "
                "ON CONFLICT(key) DO UPDATE SET value = 'true'"
            )
        print(f"Quantização criada: {encoded} vetores, TurboQuant {args.qbits}-bit.")
        print("Compare recall e latência com a busca exata antes de habilitar a aproximação.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
