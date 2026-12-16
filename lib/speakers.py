"""Nome de quem fala nos participantes, a partir das legendas do Meet/Teams.

A extensão CallCopilot liga as legendas da chamada e a ponte grava `captions.jsonl` na pasta da
reunião: `{"t": seg_desde_o_inicio, "who": "Nome", "text": "...", "extends": bool}`. A legenda cresce
enquanto a pessoa fala, então cada atualização é uma linha; `extends` diz que continua a anterior.

Aqui as linhas viram falas (who, início, fim) e cada segmento da faixa dos participantes recebe o
nome de quem mais se sobrepõe a ele no tempo. Sem `captions.jsonl` (gravação pelo OBS, legenda
desligada), nada muda: o segmento fica com o rótulo genérico.

Uso direto (diagnóstico):  python3 speakers.py <pasta_reuniao>
"""

from __future__ import annotations

import json
import os
import re
import sys

# A legenda aparece depois que a pessoa já começou a falar e some um pouco depois do fim.
LEAD = float(os.environ.get("CAPTION_LEAD", "2.5"))
TAIL = float(os.environ.get("CAPTION_TAIL", "1.5"))
# O Meet chama o dono da gravação de "Você"/"You": essa fala é do mic, não dos participantes.
SELF = re.compile(r"^(you|você|voce|tu|voi|io|eu|me)$", re.I)


def load_turns(meeting_dir: str) -> list[dict]:
    path = os.path.join(meeting_dir, "captions.jsonl")
    if not os.path.isfile(path):
        return []
    turns: list[dict] = []
    open_turn: dict[str, dict] = {}
    with open(path, encoding="utf-8") as f:
        for ln in f:
            try:
                r = json.loads(ln)
                t, who, text = float(r["t"]), str(r["who"]).strip(), str(r.get("text", "")).strip()
            except (json.JSONDecodeError, KeyError, TypeError, ValueError):
                continue
            if not who or SELF.match(who):
                continue
            cur = open_turn.get(who)
            if r.get("extends") and cur is not None:
                cur["end"], cur["text"] = t, text
            else:
                cur = {"who": who, "start": t, "end": t, "text": text}
                open_turn[who] = cur
                turns.append(cur)
    return turns


def name_for(start: float, end: float, turns: list[dict]) -> str | None:
    """Quem mais se sobrepõe ao segmento [start, end] (tempos da reunião inteira)."""
    score: dict[str, float] = {}
    for t in turns:
        lo, hi = max(start, t["start"] - LEAD), min(end, t["end"] + TAIL)
        if hi > lo:
            score[t["who"]] = score.get(t["who"], 0.0) + (hi - lo)
        elif end <= start and t["start"] - LEAD <= start <= t["end"] + TAIL:
            score[t["who"]] = score.get(t["who"], 0.0) + 0.01  # segmento sem duração
    return max(score, key=score.get) if score else None


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    turns = load_turns(sys.argv[1])
    names = sorted({t["who"] for t in turns})
    print(f"{len(turns)} falas nas legendas; participantes: {', '.join(names) or '(nenhum)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
