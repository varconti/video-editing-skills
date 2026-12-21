# Medir um plano de referência

Escolha um plano curto e marque o primeiro e o último quadro úteis. Se tiver as posições exatas do gerador, priorize-as. Para vídeo renderizado, selecione um detalhe texturizado de cada região no quadro inicial. Evite misturar planos, legendas e bordas móveis. Confira o detalhe no início, no pico e no fim com a imagem em tamanho real.

Use Python com NumPy e opencv-python-headless no ambiente ativo. Exemplo para uma imagem de 1920 × 1080 com dois recortes.

```bash
python3 -B scripts/motion_probe.py analise.mp4 --start 0 --frames 15 --fundo 8 310 79 137 --objeto 418 178 95 82
```

Troque o caminho, o primeiro quadro (base zero), a quantidade e os retângulos `X Y largura altura` em pixels, com origem no canto superior esquerdo. Pode usar apenas uma região. Sem ambas, `quadro` estima o movimento predominante. Acrescente `-o caminho.json` para criar um arquivo novo.

- Em `tracks.<região>.frames`, `time_s` vem do tempo do quadro no vídeo. `x,y` acompanham o centro inicial da região. `dx,dy` e `step_px` são o vetor e a distância desde o quadro anterior. X cresce à direita e Y para baixo.
- `speed_px_s` mede velocidade escalar média do intervalo. A partir do terceiro quadro, `speed_change_px_s2` negativo indica frenagem. `acceleration_px_s2` também capta mudança de direção. As diferenças são calculadas entre os centros dos intervalos, sem suavização. Pequenos erros de posição crescem ao derivar.
- `scale` começa em 1 e `rotation_deg` em 0, positiva no sentido horário. Compare também as taxas `scale_per_s` e `rotation_deg_s`. Uma aproximação pode manter o centro parado. O ajuste por similaridade descreve o que aparece em tela. Não identifica câmera física, profundidade ou keyframes originais.
- O fluxo óptico de ida e volta acompanha pontos do primeiro quadro. O RANSAC rejeita pontos incompatíveis. `confidence` entre 0 e 1 combina proporção de pontos aceitos, quantidade e resíduo. É uma indicação local, sem garantia contra deriva, oclusão ou padrões repetidos. Confira `inliers` e `residual_px`.
- Retorno 0 indica medições completas. Retorno 1 mantém o JSON com falhas. Onde faltar textura ou consenso, a trilha para e os quadros seguintes ficam `untracked`. Recomece em outro recorte. Separe cortes manualmente mesmo se a trilha sobreviver. Retorno 2 indica erro de entrada, leitura ou gravação.

## Da medição à edição

Para inspecionar o valor e sua derivada, execute `python3 -B scripts/motion_plot.py caminho.json curva.html` com a saída do probe e um destino novo. Use as setas ou a régua. O HTML inclui dados e nome do vídeo, sem a mídia. Não compartilhe sem conferir a origem.

1. Identifique o mesmo ponto de atenção nos dois planos. Marque a preparação, maior deslocamento, mudança de direção, contato e repouso que realmente existirem. Compare fundo e objeto. Subtrair trajetórias só isola movimentos quando o fundo faz translação pura. Em zoom, rotação ou paralaxe, mantenha as curvas separadas e examine o registro visual.
2. Alinhe pelo evento correspondente. Normalize posições pela largura e altura e converta pelo tempo dos quadros para o fps de destino. Preserve duração de leitura e a intenção de cada gesto. Inspecione os quadros junto aos picos para distinguir movimento de perda de pontos.
3. No AE ou no gerador, comece com poucas chaves nos eventos e ajuste as tangentes. Use `curve.py` apenas para uma Bézier escalar compatível. Em movimento complexo, trate eixos, escala e órbita conforme o plano. Evite criar uma chave por amostra ou somar a mesma câmera ao recorte. Meça a prévia e compare início, pico, freada e chegada com o mesmo detalhe da referência.

## Antes de redesenhar uma curva

Uma queda de velocidade de um único quadro pode ser uma retenção da imagem. Compare o detalhe nos quadros anterior, suspeito e seguinte. Se os intervalos repetirem, confira a taxa da mídia, da composição e da sequência e como o material foi conformado. Compare com a fonte quando disponível antes de atribuir a causa ao easing. Uma pose sustentada pode ser intencional.
