# Repertório de direção por cena

O [catálogo](repertorio.json) reúne quinze propostas de uso por cena organizadas a partir de [referências visuais públicas](https://github.com/Vincentwei1021/mg-styles-15). Escolha uma técnica que ajude a responder à dificuldade do plano. Para navegar por intenção, consulte [linguagens de direção](linguagens.md).

```sh
python3 -B scripts/repertorio.py --estilos --lista
python3 -B scripts/repertorio.py --linguagem "SaaS Demo" interface
python3 -B scripts/repertorio.py --estilos evento
```

## Como decidir no corte

- Identifique o que precisa mudar e o que está aprovado. Exemplo de hipótese útil para uma demo é conseguir seguir o mesmo cartão até o mosaico sem perder o clique. Em um filme de fundador, pode ser perceber o efeito de uma decisão antes da próxima fala.
- Se houver dúvida, compare um trecho curto com a base preservada. Mude uma variável por vez, mantenha a duração e o som quando independentes do teste. Para áudio, compare em nível equivalente. Observe a sequência inteira na velocidade real e no tamanho de consumo. Dispense o tratamento se não houver ganho claro.
- Use o mapa que já existe. Quando couber, anote a decisão nos campos `beat`, `focus`, `curve`, `texture`, `blur`, `sound` ou `editable`. Não gere um relatório de referências ou uma rodada adicional de aprovação por rotina.
- Em capturas, mantenha ação, dados e latência reconhecíveis. A voz acabar não prova que o sistema processou, e o toque não prova sucesso. Quando a marca pedir cartela fixa, entre em corte seco. Para só revisar, transcrever, exportar ou corrigir uma grafia, preserve os demais elementos.

## Diagnóstico de movimento

Para avaliar material real, meça o mesmo detalhe no render final, por exemplo a ponta do cursor ou um canto do cartão, usando coordenadas de tela em pixels, depois de escala, câmera e parentesco.

```sh
python3 -B scripts/spacing.py pontos.json --corte 35
```

Com `[[33,10,10],[34,14,13],[35,18,16],[36,22,19]]`, os passos antes, durante e depois da troca valem 5 px/quadro. O quadro 35 é o primeiro do plano seguinte. Confira também o sinal de dx e dy e a mudança de direção em graus, que fica indefinida no repouso. Uma mudança de 180° pode passar despercebida olhando apenas a distância. O script aceita pontos já medidos, sem rastreamento automático e sem um limiar universal de aprovação. Use para ações contínuas. Um corte expressivo, uma espera ou uma parada no clique podem pedir uma quebra deliberada.

Para o mosaico, compare primeiro continuidade do quadro principal. Depois, se houver disputa de foco, teste o atraso dos vizinhos baseado nas posições finais. Em um contorno ilustrado, isole a cadência antes de mexer no movimento geral. Para o som, fixe os marcadores no evento real antes de escolher timbres. Reveja a versão vencedora no contexto da sequência e preserve os controles editáveis.
