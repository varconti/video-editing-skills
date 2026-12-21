---
name: media-delivery-qc
description: "Conferir arquivos de vídeo ou áudio renderizados antes da entrega e investigar falhas de exportação, quadros pretos, congelamentos, silêncio, níveis, continuidade de movimento e sincronia entre cortes e ataques sonoros."
---

# Controle de qualidade da entrega

Trabalhe em **somente leitura** sobre o arquivo exportado. Identifique a versão exata e o destino de cada entrega. Faça uma conferência por variante, mesmo quando todas vierem da mesma sequência. Se o pedido se limitar ao formato ou a um arquivo de áudio, dispense a revisão visual das emendas.

## Executar localmente

O verificador técnico usa Python 3, FFmpeg e ffprobe disponíveis no PATH. A partir da pasta da skill, substitua o arquivo e forneça apenas os requisitos confirmados.

```sh
python3 scripts/check_media.py entrega.mp4 --expect-size 1080x1920 --expect-fps 30000/1001 --require-audio
```

Sem os parâmetros de expectativa, o comando apenas mede e sinaliza ocorrências. Consulte `--help` para codecs, duração, canais, pico verdadeiro e limiares. A saída é um relatório JSON. O retorno 0 confirma a execução e as expectativas informadas, 1 indica divergência e 2 indica que a verificação não pôde terminar. Intervalos sinalizados precisam de revisão mesmo com retorno 0. O programa decodifica a primeira pista de vídeo que não seja capa e a primeira pista de áudio. Outras pistas aparecem no inventário.

Em vídeos editados, siga a [revisão de emendas](references/cortes.md) para comparar cortes, gerar pranchas e localizar ataques de som. Essa etapa adicional usa NumPy e OpenCV no ambiente Python ativo. Se a revisão conjunta de `video-production-workflow` já executou os dois verificadores para o mesmo arquivo e requisitos, aproveite os resultados.

## Conferência técnica por arquivo

1. Separe exigências confirmadas de valores apenas observados. Confronte cada versão com sua própria especificação. Sem meta definida, informe a medida e deixe a conformidade em aberto.
2. Identifique contêiner, duração, dimensões codificadas, proporção de exibição, rotação, taxa média de quadros, codecs e informações de cor disponíveis. Preserve taxas fracionárias como `30000/1001`. Compare o tamanho codificado antes de qualquer redimensionamento do reprodutor. Confira os tempos dos quadros quando a cadência for variável ou houver dúvida de sincronia.
3. Inventarie todas as pistas e identifique quais foram de fato analisadas. Desconsidere imagens de capa ao escolher a primeira pista de vídeo. Confira presença de áudio quando exigida, canais, frequência de amostragem, idioma e conteúdo de cada faixa relevante. Se a medição cobrir só a primeira faixa, declare o alcance e repita nas demais exigidas.
4. Verifique se é possível decodificar até o fim. Separe o resultado da decodificação integral daquilo que foi assistido ou ouvido. Se só foi possível reproduzir amostras, informe quais. Não conclua que o restante está íntegro.
5. Meça loudness integrado em LUFS e pico verdadeiro em dBTP por faixa quando houver medição disponível. Compare com os limites fornecidos. Um pico amostral em dBFS não substitui o pico verdadeiro. Se faltar medição, marque o item como pendente.

Quando a especificação admitir aproximação e não trouxer tolerância própria, referências de triagem são 0,001 fps para a taxa média e 0,1 s para a duração do contêiner. Para duração fechada em quadros, confira a contagem exata. A exigência da entrega prevalece.

## Localizar ocorrências e ouvir o contexto

Registre a pista e o tempo decorrido desde o início do arquivo, em segundos ou `HH:MM:SS.mmm`. Se também usar timecode da sequência, indique a origem de cada marca. Registre início e fim de cada intervalo. Deixe o fim em aberto se não tiver sido observado.

| Indício | Ponto de partida para a busca | O que conferir na reprodução |
|---|---|---|
| Preto | A partir de 0,5 s | Fade previsto, separação de blocos ou lacuna na exportação |
| Congelamento técnico | A partir de 1 s, com limiar de diferença de −60 dB quando aplicável | Repetição indevida, imagem estática intencional ou travamento com áudio correndo |
| Silêncio | A partir de 0,7 s abaixo de −50 dB | Pausa de fala, respiro, mute, canal ausente ou corte abrupto de cauda |
| Quase imobilidade editorial | A partir de 0,6 s | Tempo de leitura, espera de interface, repouso ou cartela final |

Use esses valores para localizar trechos. Revise também flashes ou falhas de um quadro nas emendas. Para cada ocorrência, veja e ouça alguns instantes antes, durante e depois, em velocidade normal. Compare com o original e a intenção da montagem antes de classificar como defeito.

## Conferir o mapa de cortes

- Use o mapa **da mesma versão**. Confira a taxa real, a soma das durações das cenas em quadros e o total decodificado. Se divergirem, registre a incompatibilidade e examine o render por conta própria. Sem mapa compatível, descreva mudanças candidatas e deixe a correspondência com o plano sem confirmação.
- Conte a partir do quadro zero. Cada corte aponta para o primeiro quadro do plano novo. Exclua o início e o fim do filme da lista de cortes. Em intervalos com fim exclusivo, o quadro final indicado já pertence ao trecho seguinte.
- Associe primeiro as coincidências exatas. Depois procure até **um quadro de cada lado** quando essa margem fizer sentido. Cada mudança só pode explicar um corte. Use tolerância zero para uma passagem que exija continuidade exata. Calcule o desvio como quadro observado menos previsto. Um desvio positivo indica que a imagem mudou depois.
- Priorize mudanças sem marca, cortes previstos sem salto nítido e desvios de quadro. Uma troca de página na tela pode causar um salto legítimo. Uma fusão ou um movimento pequeno pode passar despercebido.

## Ler a emenda com imagem e som

1. Examine os quadros **−2, −1, 0, +1**, nessa ordem. O zero local é a mudança observada ou, se ela for sutil, o corte previsto. Na borda do arquivo, diferencie a ausência de um quadro vizinho de um quadro preto real.
2. Compare direção, velocidade aparente, escala e posição do assunto. Fundo estável, rolagem ou um objeto grande podem dominar uma medição global. Isole a região relevante no original e confira no tamanho final. Uma miniatura de 320 px no lado maior pode esconder pequenos movimentos.
3. Ouça o ataque sonoro mais próximo do quadro de referência. Calcule tempo do ataque menos tempo da imagem. Um valor negativo indica antecipação. Use **±80 ms** como janela inicial de escuta. Voz e percussão também geram ataques. Se a leitura for inconclusiva, ouça as pistas isoladas e confira a ação no editor, sobretudo se houver lacunas temporais. Ausência de medida não prova silêncio.
4. Separe a cartela final das pausas do corpo a partir do primeiro quadro dela. Confira a emenda, a duração total, o tempo de repouso final, a leitura e a última cauda de áudio. Só classifique o repouso como excessivo se houver limite ou problema observado.

Se uma emenda prevista no quadro 775 aparecer no 776, com ataque a −45 ms do quadro observado, registre o atraso visual de um quadro e a antecipação sonora separadamente. Ouça a passagem para identificar se o ataque pertence à ação, à fala ou à música. Evite deslocar imagem, encurtar pausas ou aprovar a versão só pelas medidas.

## Fechar a revisão

Reproduza o arquivo real no início, no meio, no fim, em cortes representativos e nos pontos sinalizados. Confira enquadramento, cor, sincronia labial, entradas e saídas de gráficos, texto, contraste, posição e tempo de leitura das legendas em cada formato. Se houver SRT, confira também ordem, tempos, sobreposições e correspondência com a fala. Confira no vídeo se a gravação das legendas na imagem era exigida.

Entregue um resultado por variante, separando três partes.

- **Medições** com requisito, valor encontrado, pista e estado de cada teste. Distinga conformidade com o requisito, divergência medida e verificação incompleta.
- **Reprodução** com trechos realmente vistos ou ouvidos, evidência por tempo e classificação de cada ocorrência confirmada ou intencional.
- **Pendências** com suspeitas, falta de especificação, falhas de leitura, pistas ou cortes sem cobertura e o próximo ponto a conferir. Se as imagens de revisão forem uma amostra, identifique a cobertura.

Mantenha pranchas e trechos de revisão privados. Se o pedido incluir relatório em arquivo, salve uma nova versão. Após qualquer correção, repita a conferência no novo render.
