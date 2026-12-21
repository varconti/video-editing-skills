# Movimento nas interfaces

Veja a interação inteira antes de animar. Localize a ação, o retorno imediato, a espera e a prova do resultado. Se o cursor, a mudança de tela e a resposta nativa já conduzem o olhar, preserve a sequência limpa. Evite narrar cada passo com faixas de progresso, setas, pulsos ou sons. Se dois estados se confundirem, dê primeiro tempo para ler a diferença. Teste um único destaque localizado se a dúvida persistir. Preserve o texto e o comportamento da captura.

Use os controles abaixo nas camadas recriadas ou ilustrativas, conforme o projeto.

## Entrada, sequência e repouso

- **Atenção**. Escolha um elemento principal. Faça o contêiner chegar antes dos detalhes. Adie um grupo secundário por alguns quadros se a hierarquia não estiver clara. Para uma lista densa, agrupe linhas. O deslocamento de entrada termina antes da leitura.
- **Massa e aceleração**. Em uma resposta curta, comece rápido e reduza a velocidade até o alvo. Entre posições visíveis, acelere e freie. Para chamar atenção para um encaixe físico raro, teste uma pequena preparação antes do deslocamento. Não antecipe resultado nem acrescente balanço ao valor, texto ou câmera de uma demo de pagamento.
- **Origem e profundidade**. Ancore painéis ao controle de origem. Quando houver disputa de foco, teste contraste ou luz na superfície. Preserve o conteúdo que prova a ação. Desfoque seletivo só quando a velocidade pedir. Reduza a amplitude e o tempo de saída para liberar o próximo foco.
- **Ritmo e som**. Se houver som de contato, alinhe-o ao toque observado. Mostre espera apenas durante o processamento. Se a interface já comunica o resultado, deixe essa resposta em evidência. Quando for necessário recriar um aviso, respeite o primeiro quadro que comprova o estado. Ao repetir uma operação ou usar teclado, mantenha a troca de estado direta.

## Amostrar no gerador

Copie [ui_motion.mjs](../scripts/ui_motion.mjs) para o código da cena. O módulo retorna parâmetros por quadro, sem executar o relógio do navegador. Quando houver `cueMap` gerado por [film.py](tools.md), use os IDs existentes. O exemplo usa três IDs fictícios.

```js
import { fromCues, groupAt } from './ui_motion.mjs'
const ui = fromCues(frame, film, {
  press: 'pressionar', processing: 'processar', result: 'confirmar',
  outcome: 'success', reduced
})
const rows = groupAt(frame, {at: film.cueMap.confirmar.at, fps: film.fps, items: 3, reduced})
```

- Use o quadro global do filme. O cue de resultado precisa de `basis` e `confirmedAt` conferidos. `actionAt(frame,{fps,press,processing,result,confirmedAt,basis})` aceita também tempos explícitos. Para espera sem resposta, use `result:null`. Para erro use `outcome:'error'`. Controle a montagem da camada por `showResult`, adote `scale` no botão, `resultOpacity` e `resultY` no grupo do resultado e `strokeProgress` no traçado. Mantenha o texto também no erro.
- `groupAt` retorna `start`, `end`, `opacity` e `y` em pixels de referência. Ajuste `travel`, `durationMs`, `staggerMs` e `exit` ao tamanho e ao tempo de leitura. Para AE, use as curvas exportadas `curves` com [curve.py](tools.md) em uma propriedade escalar compatível. Não aplique uma segunda curva à mesma propriedade.
- Em prévias interativas, derive `reduced` de `matchMedia('(prefers-reduced-motion: reduce)').matches`. Preserve a informação sem deslocamento. Em filme, compare uma versão reduzida quando necessário. Confira o gesto, o quadro anterior à prova, o primeiro quadro válido e a leitura final com e sem som.

Referência de direção [LottieFiles Motion Design](https://github.com/LottieFiles/motion-design-skill). O módulo é local e independente do formato de exportação.
