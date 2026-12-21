# Trilha e animatic

## Escolha com a voz em cena

Se a faixa já estiver aprovada, preserve a edição e a automação de volume. Com a escolha em aberto, ouça as referências da marca e traduza o que importa para esta peça em critérios de seleção, como espaço para a voz, tipo de ataque e evolução da energia. Prepare audições curtas no mesmo corte. Dê a cada candidata uma entrada musical e uma resolução que funcionem na duração real. Mantenha a mesma fala, no mesmo nível e posição, e compense as diferenças de volume percebido entre as músicas. Ao alternar A/B, continue do mesmo ponto do filme.

Ouça a primeira frase, uma passagem densa de produto, uma mudança de energia ou de locutor e o fechamento. Onde a melodia disputa uma palavra? Onde a própria música sustenta a transição? O acorde tem tempo para terminar sob a marca? Ajuste o trecho ou o arranjo antes de sacrificar uma pausa de leitura. Registre no projeto a versão escolhida, as emendas e o crédito necessário. Mantenha referências de audição interna separadas das faixas liberadas para a peça.

Se houver uma assinatura sonora aprovada, preserve-a. Quando o fechamento pedir uma passagem entre som de objeto e música, experimente prolongar uma nota do acorde com o timbre que já apareceu na cena. Por exemplo, prolongue a ressonância do vidro até a resolução harmônica. Compare com a música sozinha e retire a camada se ela encobrir a última sílaba ou criar um segundo final.

## Mapa da faixa escolhida

Execute na pasta de trabalho, ajustando o caminho até o script. Use a trilha isolada e autorizada, com o mesmo ponto de entrada e as mesmas emendas da montagem. Para escolher a duração antes do corte, use a música completa. A análise funciona sem um acervo de efeitos.

```sh
python3 -B scripts/sfx.py music faixa.wav --target 30 --flex 1.5 --out estudo-01
python3 -B scripts/sfx.py music trilha-da-montagem.wav --plan filme.json --events efeitos.json --out estudo-02
```

- Confira `music.json` e `beats.csv`. Posições em segundos e quadros globais, origem zero. Para trabalhar sem plano, informe `--fps 30000/1001` ou a taxa real. O padrão avulso é 30. Use `--events` apenas se houver uma lista de eventos do comando `plan`. Os arquivos são criados em pasta nova.
- O detector mede ataques espectrais e periodicidade. `bpm` é o pulso dominante, `confidence` é uma medida de regularidade, sem interpretação estatística. As batidas são aproximadas aos ataques locais. Confira a contagem ouvindo início, meio e fim. Se houver dúvida entre tempos duplos ou meios, use `--bpm 110` com a contagem verificada. Para rubato ou mudanças de andamento, analise as seções separadamente. Se não houver pulso, use `sections`, `level_db` e a escuta.
- `--meter 4` supõe quatro tempos por compasso. A fase é estimada por acentuação. Se `bar_reliable` for falsa, as barras são candidatas. Ouça a resolução harmônica e marque com `--first-bar 1.26` o início conferido de um compasso, em segundos. `drops` marca aumentos sustentados de energia. Um aumento pode ser apenas uma entrada de instrumento.
- `suggestions` compara a duração fixa com alternativas dentro de `--flex` segundos, padrão zero. Conserva o áudio integral ou propõe retirar uma passagem entre dois inícios de compasso com diferença local de até 6 dB. `omit` é o intervalo a retirar, em segundos. Escute harmonia, frase e cauda nos dois lados. A saída não corta a trilha. Se a faixa for curta ou faltar um encaixe, escolha outro trecho ou reveja o arranjo.
- `checks` compara cortes, cues e eventos com a batida mais próxima. Valor positivo em `offset_ms` indica imagem posterior. `--tolerance-ms 80` é um ponto de partida para escuta. Proteja a fala, a legibilidade e a resposta real da interface. Um aviso não exige mover o corte.

## Sincronização de um grafismo livre

Use `markers` diretamente no gerador ou adicione um cue deste tipo em `scenes[].cues` no plano de origem. Todos os quadros da entrada são locais à cena. O fim é exclusivo.

```json
{"id":"titulo","kind":"graphic","focus":"título","basis":"revelação livre","locked":false,"musicAnchor":"beat","in":28,"at":32,"out":42}
```

Escolha `beat`, `bar` ou `drop`. O comando alinha o evento mais próximo dentro da janela disponível e gera um novo `animatic.json` validado por film.py quando há correspondência. Use seu `cueMap` no gerador e confira a chegada. O mapa original fica intacto. Revise `alignment` para ver as exceções. Um evento sem marca válida mantém sua posição. Não use a opção em ação de produto, fala ou sinal de sucesso. Para sonorizar, derive os efeitos do novo mapa depois da revisão da imagem.

Na montagem, passe o mesmo `music.json` à [análise de ritmo](../../video-production-workflow/references/ritmo.md) quando o áudio estiver alinhado. Refaça o mapa se mudar o ponto de entrada, o arranjo ou a duração.

Implementação local inspirada no [guia de som do Huashu Motion](https://github.com/alchaincyf/huashu-motion/blob/main/skills/huashu-motion/references/sound.md).
