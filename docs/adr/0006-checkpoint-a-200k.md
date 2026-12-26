# ADR 0006 — Soglia del checkpoint a 200k

Data: 2026-11-07 · Stato: accettata

## Contesto

Il consumo segue il contesto medio. Nella sessione 13 il contesto cresceva di circa 5–6k token al minuto
di gioco, e il resume impiegava circa un minuto. Con la base attesa di ~55k (ADR 0003 e 0005):

| Soglia | Pausa circa ogni | Contesto medio | Rispetto a oggi (~240k) |
|---|---|---|---|
| 300k | 45 min | ~175k | −25% |
| 200k | 25 min | ~125k | −45% |
| 150k | 17 min | ~100k | −55% |

## Decisione

`context_size.py` passa da `DEFAULT_LIMIT = 300_000` a `200_000`. Restano invariate le regole del
checkpoint: solo nelle pause naturali, mai con un combattimento, un tiro, un voto, un inseguimento
o un enigma aperti. Il `/clear` lo scrive Valerio.

## Conseguenze

- Circa una pausa ogni 25 minuti, che Valerio considera accettabile (una pausa "per il bagno").
- Se in un combattimento lungo si supera la soglia, si aspetta la fine: la soglia è un invito, non un obbligo.
- Da verificare alla prossima sessione con le misure reali dei transcript.

## Correzione del 2026-12-26

La base dopo un resume è risultata molto più alta del previsto: nelle 24 conversazioni di gioco tra il
29 novembre e il 26 dicembre la prima attesa dell'autorun cade tra 126k e 227k (di solito 165-180k). Con
200k fissi il checkpoint tornava dovuto dopo pochi turni. Il limite è ora il maggiore tra 200k e «base + 100k»,
dove la base è il contesto alla prima `autorun_wait.py` della conversazione. I 100k vengono da una stima: un
checkpoint più il resume costano circa 4,6M di token letti, la conversazione cresce di circa 1,1k per chiamata,
e il punto più economico è √(2 × 4,6M × 1,1k) ≈ 100k.
