# Direção de cena

Escolha pelo que falta ao plano. Em uma revisão de curva, use apenas a [medição de movimento](medicao.md) se houver referência para comparar. Em uma série, verifique a [biblioteca do cliente](biblioteca.md) antes de redesenhar. Para transcrição, ajuste técnico, troca de texto ou entrega de corte aprovado, preserve as escolhas editoriais. O estudo de uma referência não concede direito de reproduzir seus ativos.

## Estrutura narrativa e aberturas

Quando o ângulo estiver aberto, assista a uma ou mais referências pertinentes ao formato. Para cada uma, localize no tempo a primeira pergunta que o público pode fazer, o obstáculo, a nova informação que muda a leitura e a imagem que entrega a resposta. Separe o que a narração promete do que o plano comprova. Com uma só amostra, trate o padrão como hipótese. Leve a lógica para um caso original do cliente.

Compare até três aberturas curtas no papel ou no animatic, usando o mesmo corpo, a mesma promessa verificável e o mesmo ponto de chegada. Mude o ponto de vista. Uma demo de navegador remoto, por exemplo, comporta três escolhas.

| Caminho | Primeiro gesto | Pergunta a resolver |
|---|---|---|
| Resultado | Mostrar o primeiro estado inequívoco da sessão ativa e voltar à origem | Como a sessão apareceu? |
| Obstáculo | Mostrar uma limitação real do fluxo anterior, se documentada | Como sair dessa situação? |
| Decisão humana | Usar a fala ou o gesto que inicia uma tarefa concreta | O que acontece depois do pedido? |

Escolha a entrada que torna a prova mais fácil de reconhecer no formato previsto. Se duas só trocam palavras, descarte uma. Em entrevista, mantenha frases verificáveis, contexto, ressalvas e causalidade. Em lançamento sem som, veja se o primeiro gesto se sustenta sem voz. Se a entrada já foi aprovada, pule as variantes. Produza apenas o necessário para decidir, de preferência no trecho de maior risco. Não imponha uma duração fixa ao piloto.

## Fala e coreografia da informação

1. Marque na montagem atual a palavra, a sílaba tônica, o gesto ou a mudança real de estado que precisa ser vista. Verifique a forma de onda e a imagem. Uma transcrição automática dá pistas. Nunca divida a frase por igual para simular sincronismo.
2. Em uma lista densa, experimente apresentar o conjunto, destacar a unidade nomeada e reaproveitar o conjunto no próximo passo. Mantenha uma referência espacial durante a mudança. Exemplo do [LABS, 0:52–1:01](https://www.youtube.com/watch?v=rhH3yub_5aA&t=52s) em que os cartões viram anexos. Para dados, uma linha pode se tornar a curva que ela explica. Se o agrupamento não fizer sentido, prefira corte.
3. Separe preparação, ênfase e leitura. A preparação pode conduzir o olho antes da palavra. Uma confirmação visual ou sonora só começa quando existe evidência do resultado. Se a resposta demora, represente o intervalo real ou indique a elipse. Se a fala se sobrepõe ao clique, decida qual conduz o olhar. Não anime cada palavra.
4. Reveja com som na velocidade final, sem som e com as legendas na tela menor. Se um destaque distrair, teste mantê-lo estático. Depois de um trim, troca de locução ou retime, refaça os tempos locais afetados e confira a volta da fala no corte seguinte.

### Marcas opcionais no mapa existente

Com `scripts/film.py check`, use `events` para pontos simples. Quando a relação entre voz, elemento e prova precisar sobreviver às revisões, use `cues` na própria cena. Não duplique os mesmos pontos em `events`. Exemplo ilustrativo para uma cena de 90 quadros.

```json
{
  "layers": [{"name":"painel","in":0,"out":90}],
  "cues": [
    {"id":"pedido","at":18,"in":14,"out":29,"focus":"botão","basis":"gesto que inicia o pedido","layer":"painel"},
    {"id":"resposta","at":60,"in":60,"out":78,"focus":"resultado","basis":"primeiro estado concluído na captura","layer":"painel","confirmedAt":60}
  ]
}
```

Os tempos são inteiros locais, começando em zero. Use um ID estável e único por filme. `at` marca a ênfase. A janela opcional `[in,out)` deve contê-la. Sem janela, vale o quadro da marca. `layer` opcional vincula a janela a uma camada existente. `confirmedAt` é o primeiro quadro de prova verificada nessa cena. Quando informado, impede que a janela comece antes da prova. Separe a marca de preparação da de sucesso. Se a prova for de outra cena, confira a ordem no corte completo.

A saída `cueMap` calcula a posição global na sequência e `reviewFrames` inclui a vizinhança das marcas. O cálculo não interpreta pixels, não detecta sozinho a palavra ou o sucesso e não altera o projeto. Uma camada pode começar antes da marca. Confira sua opacidade e os efeitos no quadro anterior à confirmação. Após revisar os tempos, use os eventos no gerador, nos marcadores do Premiere ou nas chaves do AE conforme a ferramenta disponível. Leia o resultado de volta.

## Apresentador, interface e motion

- Use o rosto em tela cheia quando a expressão carregar a ideia. Ao chegar à demonstração, descubra se o gesto, a direção do olhar ou a pausa entrega o foco ao produto. Se a presença humana já cumpriu o papel, corte para a tela mantendo a voz.
- Caso a reação seja importante durante a ação, ensaie o apresentador em área livre. Marque no início, meio e fim a silhueta, os olhos, o arco da mão, os controles acionados e a faixa das legendas. Posicione o ponto de interesse do gráfico no destino do gesto. Preserve orientação e escala das pessoas. Rosto, mãos e botão devem permanecer legíveis na passagem inteira.
- Antes de recortar alguém, teste uma divisão simples. Se o recorte ajudar, confira cabelo e contornos em movimento a 100%, preserve a gravação original e mantenha matte, fundo e grafismo ajustáveis. Evite um zoom duplo, com câmera e interface disputando o mesmo instante.
- Na montagem, mantenha fala e imagem original disponíveis, gráficos e foco em camadas próprias, legendas separadas. Um único controlador por transformação. Em vertical, componha de novo e teste uma alternância rosto → produto → reação se o quadro compartilhado ficar pequeno. Compare com o corte direto no mesmo áudio. Retire o apresentador reduzido se ele não acrescentar uma reação ou um gesto.

Na dúvida sobre clareza, faça uma [leitura cega](leitura-cega.md) da passagem. Respeite o escopo da revisão e as decisões de marca.
