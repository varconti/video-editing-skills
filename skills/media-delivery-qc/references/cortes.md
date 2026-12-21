# Revisão de emendas

Use para conferir um corte, uma versão com novas transições ou a sincronia do arquivo final. É uma segunda leitura visual e sonora inspirada no [Motionmaxxing](https://github.com/Tejashmakwana/motionmaxxing/blob/main/scripts/look.py). O programa usa FFmpeg, FFprobe, NumPy e OpenCV locais. Ative o ambiente Python em que NumPy e OpenCV estão instalados.

## Executar

A partir da pasta desta skill, aponte para um arquivo local, o mapa da **mesma versão** e uma pasta de trabalho nova. A prancha contém imagens do projeto. Mantenha-a privada.

```sh
python3 -B scripts/cut_review.py "/caminho/revisao.mp4" --plan "/caminho/filme.json" --out "/caminho/conferencia-01"
```

- Sem `--plan`, mede mudanças candidatas. Se houver mapa do `film.py`, soma `scenes[].frames`. O total precisa coincidir com a decodificação. Como alternativa, passe `{"cuts":[72,{"id":"resultado","frame":775}]}`. O primeiro quadro tem índice zero. A entrada de cada corte é o primeiro quadro do plano novo. Não inclua o início ou o fim do filme como cortes. Um `fps` declarado é conferido contra os tempos reais.
- Para excluir uma cartela intencional das pausas do corpo, use `--tail-frame 840` com o primeiro quadro correto. A emenda, o tempo quase imóvel no fim e a duração total continuam registrados. Se houver limite explícito para repouso final, omita `--tail-frame` e informe `--hold-warn` em segundos. Sem limite, o tempo é apenas uma medida.
- O retorno 0 indica revisão calculada. O retorno 2 indica falha ou entrada incompatível. Se o render for diferente do mapa, confira a versão e mantenha o diagnóstico. É possível medir o arquivo sozinho sem afirmar que as emendas conferem.

## Conferir

Abra `index.html` localmente. A coluna 0 marca a mudança detectada, ou o ponto previsto se a mudança foi sutil. Leia −2, −1, 0, +1 nessa ordem. A ausência de vizinho na borda aparece como um espaço preto com traço no rótulo. Em mais de 80 pontos, o HTML distribui as pranchas pelo filme. Aumente `--max-sheets` para cobrir todos. O `review.json` sempre lista todos os eventos medidos.

1. Confira primeiro as mudanças sem marcação, os pontos previstos sem salto nítido e as diferenças de quadro. `frame_delta` positivo indica imagem posterior ao mapa. O pareamento aceita um quadro para cada lado, configurável por `--tolerance 0` para coincidência exata. Uma troca de página dentro de uma captura pode produzir um salto legítimo. Dissolves e movimentos pequenos podem ficar abaixo da sensibilidade.
2. Compare a direção e a escala aparentes dos dois lados do corte. O deslocamento do centro em pixels da miniatura e a escala entre quadros vêm de pontos com movimento coerente. Fundo estável, rolagem e objeto grande podem dominar a estimativa. Para isolar câmera e objeto, use medição por região no plano original.
3. Em `holds`, compare trechos quase imóveis de pelo menos 0,6 s, ajustáveis por `--freeze`, com pausas de leitura, telas de espera e o original. `end_exclusive` fica fora do intervalo. A análise usa imagens de 320 px no lado maior e pode ignorar movimentos muito pequenos.
4. `nearest_attack_ms` mede o ataque espectral mais próximo na primeira pista de áudio em relação ao quadro de referência, com sinal negativo quando o ataque vem antes. `near_attack` usa ±80 ms, ajustáveis por `--attack-ms`. Voz e percussão também geram ataques. Um valor nulo indica ausência de medição válida ou de ataque. Use o ouvido e, quando disponíveis, os stems para conferir a ação real. Em arquivos com lacunas temporais, confira também o alinhamento no editor.
5. Para entrega, rode também `scripts/check_media.py` como na [skill de QC](../SKILL.md). Ele registra LUFS integrados, pico verdadeiro, falhas de formato e intervalos técnicos. Compare os avisos com o corte à velocidade normal e com o briefing. Nunca encurte uma pausa, deslize imagem ou declare aprovação por essas medidas.
