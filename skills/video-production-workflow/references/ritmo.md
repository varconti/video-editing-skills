# Ritmo do corte

Use em uma primeira montagem ou quando mudar a cadência de um trecho. Em revisões pontuais, respeite o escopo. O agente faz a medição e revê os trechos no vídeo local. Preserve versões aprovadas e os tempos reais de confirmação da interface.

## Medir

A partir da pasta da skill, com a mídia local e caminhos de saída novos em uma pasta existente, execute o necessário.

```bash
python3 -B scripts/pace.py corte.mp4 --out ritmo.json --html ritmo.html
python3 -B scripts/pace.py corte.mp4 --plan filme.json --end-frame 840 --music music.json \
  --compare outro.mp4 --compare-plan outro.json --compare-end-frame 815 \
  --out comparacao.json --html comparacao.html
```

- A única saída obrigatória é `--out`. O HTML funciona offline. Ele contém nomes e identificadores locais. Não incorpora vídeo nem áudio.
- Intervalos começam no quadro zero. `--end-frame` é o **primeiro quadro excluído** de uma cartela identificada. Ao comparar, indique também o limite da segunda versão. Alternativamente, `--tail 2.1` exclui 2,1 segundos de cada final. Sem opções, o arquivo inteiro entra na análise. Ajuste `--window` de 0,4 a 30 segundos para a unidade de leitura pertinente.
- `--plan` e `--compare-plan` aceitam o [mapa de cenas](tools.md) com `fps`, `scenes[].id` e `scenes[].frames` da respectiva versão. O programa confere os tempos e a contagem. Para vídeo de taxa variável incompatível com o relógio do plano, omita o mapa e use os tempos dos quadros da mídia.
- `--music` recebe o JSON da [skill de som](../../sound-design/SKILL.md) da **música já montada desde zero**. Use a mesma faixa nos dois cortes apenas se estiver alinhada em ambos. Diferença de duração acima de 100 ms omite a sobreposição. Pulso de confiança inferior a 0,30 oculta as batidas. Quando houver duas trilhas, gere relatórios separados.
- Use FFmpeg, ffprobe e Python com NumPy no ambiente ativo. Status 0 significa análise concluída. Status 2 indica entrada, leitura ou destino inválido.

## Decidir na montagem

1. Revise `films[].quiet_windows` e `holds` em velocidade normal. Marque onde se lê um valor, se recebe uma resposta ou se escuta uma palavra. Só teste um corte mais curto quando sobrar espera sem função e a liberdade de edição permitir. A janela destacada é uma amostra dentro do trecho.
2. Em `peak_windows`, observe qual elemento conduz o olhar. Se bordas muito ativas competem com o centro, teste remover um movimento secundário. Um pico também pode ser um corte direto ou um flash. Confira os quadros vizinhos com a [revisão técnica](../../media-delivery-qc/SKILL.md) quando for uma questão de emenda.
3. Para duas versões, compare a mesma pergunta, resposta e duração de leitura. `comparison.scene_deltas` cruza apenas IDs em comum com amostras internas nas duas versões, sem incluir pares que atravessam cortes. Valores positivos indicam maior mudança no segundo vídeo. Confira se os IDs ainda indicam a mesma ação.
4. O HTML mostra a atividade e, com a trilha, as batidas e viradas de energia. Preserve as ações comprovadas. Experimente ajustar pausas livres ou a frase musical antes de deslocar pontos importantes de interface. Faça uma revisão de compreensão sem áudio se houver dúvida.

## Interpretação

Método local inspirado na [análise de ritmo do Cinetic](https://github.com/Leonxlnx/cinetic/blob/main/skills/cinetic-studio/scripts/tempo.py). Imagens com lado maior de 192 px são comparadas cerca de dez vezes por segundo a aproximadamente 200 ms de distância. O JSON guarda os PTS decorridos de cada par em `start` e `t`, índices `previous` e `frame` e as frações alteradas do quadro, do retângulo central de meia largura e meia altura e da área externa, respectivamente `area`, `center` e `edge`. Janelas usam `first` e `last` inclusivos. Mudanças de até 16 níveis por canal em RGB de 8 bits são ignoradas.

A ordenação combina 72% da área total alterada com 28% da central. Seleciona até três janelas por grupo, com pouca atividade abaixo de 5% e picos a partir desse nível. Separadamente, destaca sequências de pelo menos 0,9 s com mudança abaixo de 3,5% do quadro e 8,5% do centro. São pontos de partida para assistir. A amostragem pode perder ações breves, sutis ou periódicas e não identifica o conteúdo lido pelo espectador. Para um gesto específico, use a [medição por quadro](medicao.md).
