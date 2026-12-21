# Direção das passagens

Escolha por projeto e por corte. Aplique apenas o que melhora a leitura da ação, o ritmo ou a integração entre materiais. Se o pedido é conferir, exportar ou polir um detalhe, preserve o restante. O guia complementa o [acabamento](finishing.md) e o [mapa de cenas](tools.md).

## 1. Prancha visual antes do animatic

Use se duas pessoas poderiam imaginar filmes diferentes a partir do roteiro, se há muitas telas ou se o tratamento é caro de refazer. Para um recorte simples de fala, uma revisão pontual ou direção já fechada, use o material existente.

- Reúna uma imagem por cena na sequência de leitura, com número, ID estável, tempo, ação e passagem para a próxima. Marque as referências provisórias. Use frames desenhados, stills fornecidos ou layouts de teste. Não apresente um painel só de textos como prova visual.
- Antes de polir, passe os olhos pela grade sem som. Verifique se a ação fica clara, se há repetição de enquadramentos e onde o olhar tem de procurar o próximo assunto. Para transições críticas, teste um trecho em movimento com áudio guia. A prancha não mostra a qualidade de uma curva.
- Se já houver um plano compatível com `film.py`, reutilize-o. Acrescente somente os campos úteis em `scenes[].board`. Não crie um segundo plano para manter. Não force uma nova etapa de aprovação.

## 2. Continuidade do objeto

Prefira uma ponte quando duas cenas descrevem a mesma ação ou o mesmo objeto muda de função. Por exemplo, o cartão de um produto pode se tornar uma célula de uma grade. Escolha o detalhe que o olho acompanha, inclusive se estiver fora do centro. Resolva a posição, escala, rotação e trajetória na tela final. Apresente as células vizinhas enquanto o cartão ainda é reconhecível. Planeje a transição antes de decidir o efeito.

Compare os dois últimos quadros com os dois seguintes, em seguida veja em velocidade real com som. Confira deslocamento por quadro e direção dos dois lados. Não reinicie o easing no limite de uma pré-comp se a ação continua. Preserve camadas editáveis e um único responsável pelo movimento de cada propriedade.

Prefira corte seco quando o clique causa uma troca imediata, quando muda a ideia ou a marca pede uma cartela estática. Preserve uma pausa para ler. Em dúvida, compare com um corte simples e mantenha a opção mais clara. Não faça morph de interface que sugira uma função inexistente.

## 3. Chegar à filmagem real

Use quando o espectador deve perceber um gesto ou uma forma contínua entre arte e filmagem. Um depoimento que entra por contraste pode pedir só corte.

1. Escolha o primeiro quadro **usado** da filmagem na sequência do destino. Registre a origem, o ponto de entrada e o quadro na timeline. Considere reenquadramento, estabilização, velocidade e formato final. Examine também os próximos quadros para entender a direção e a velocidade. Se o take ainda não existe, marque a referência como provisória e deixe o encaixe ajustável.
2. Coloque o quadro de chegada como guia desligável. Ajuste a pose de encontro, silhueta, perspectiva, escala e direção da luz. Trabalhe de trás para frente até a pose inicial. Reproduza no sentido normal. Para movimento contínuo, se o take começa em N, a animação termina em N−1, um passo antes da pose de N. Evite repetir N ou frear artificialmente para coincidir.
3. Desative a guia e confira no render e no corte. Revise com e sem som, em tempo real e quadro a quadro. Se a entrada, velocidade ou proporção mudar, recapture a guia. Uma passagem sem salto ainda precisa respeitar o look da marca.

## Gerar a prancha local

Execute da pasta da skill. O script lê o mesmo JSON de `film.py`. Cada `board` é opcional. Exemplo de campo opcional em uma cena fictícia.

```json
{"board": {
  "image": "stills/03.png",
  "anchor": "A quina do cartão da esquerda",
  "transition": "A câmera recua e revela as células vizinhas.",
  "target": "stills/04-entrada.jpg"
}}
```

Use `image` para a imagem representativa e `target` apenas para o quadro de chegada da passagem seguinte. Informe imagens locais PNG ou JPEG, com caminhos absolutos ou relativos ao plano. Para comparar uma passagem, escolha de preferência a pose de saída. Uma imagem de destino sozinha não prova sincronismo.

```sh
python3 -B scripts/storyboard.py plano.json prancha-v01.html
python3 -B scripts/storyboard.py plano.json prancha-v02.html --video animatic.mp4
```

Com `--video`, use uma prévia local com taxa constante, mesma duração em quadros e fps do plano. O script usa FFprobe e FFmpeg para amostrar cenas sem `image`. Escolha `"frame": 12` dentro de `board` para usar o quadro local 12 em vez do meio da cena. O primeiro é zero. Ainda sem imagem, a cena fica marcada como pendente. O HTML contém os stills e funciona offline. Guarde em revisão interna, sem compartilhar por padrão. Gere um nome novo a cada revisão. Saída 0 indica prancha gerada, inclusive rascunhos com lacunas. Saída 2 indica erro de entrada ou de geração.

Referências públicas de Rourke sobre [prancha](https://www.youtube.com/watch?v=cDb-wPq0Iyk&t=255s), [player e mosaico](https://www.youtube.com/watch?v=cDb-wPq0Iyk&t=134s) e [passagem para filmagem](https://www.youtube.com/watch?v=cDb-wPq0Iyk&t=940s).
