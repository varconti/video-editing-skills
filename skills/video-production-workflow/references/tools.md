# Mapa, intercâmbio e conferência

Resolva os scripts relativamente à pasta desta skill. Leia as fontes onde estão e escreva os artefatos na pasta da versão da produção. Os exemplos usam dados fictícios. Os scripts Python não abrem aplicativos. Verificação de mídia usa FFmpeg e FFprobe.

## Um único relógio

Quando uma ênfase depender de fala, gesto ou confirmação, as [marcas opcionais de direção](direcao-de-cena.md) em `scenes[].cues` entram na mesma conferência de `film.py`. A saída `cueMap` usa quadros globais. Os demais projetos podem continuar com `events`.

```bash
python3 scripts/film.py init "/path/plan-v01.json" --project "Film" --version v01 --fps 30000/1001 --size 1920x1080 --hz 48000 --shot '90:Open' --shot '120:Demo'
python3 scripts/film.py check "/path/plan-v01.json"
```

`init` cria somente arquivo novo. Repita `--shot` com a duração em quadros de cada corte da montagem principal, excluindo texturas auxiliares e overlays. Se a base é um roteiro, estime primeiro e marque as estimativas, depois ajuste com o áudio real. Use a taxa exata do projeto. `check` emite JSON para orientar o gerador, o mapa de importação e os testes. Salve em um arquivo novo se útil. Mantenha o plano como origem. Ao retimar, recalcule a saída, sem alterar os dois arquivos em paralelo.

- Preencha `source` com roteiro, versão e referência de origem, `brand` com os ativos, `generator` com a escolha e `pending` com dúvidas. Mantenha os IDs de cena estáveis mesmo se a ordem mudar. Em cada cena registre `beat` (fala, gesto ou prova), `focus`, `curve`, `texture`, `blur`, `sound` e `editable`. `review` lista decisões em branco. Assuma a decisão quando couber, inclusive a de manter a camada limpa.
- Em `events` use números locais de quadro começando em zero. Em `layers` use objetos como `{"name":"Date","in":6,"out":90,"motion":{"y":"ae","opacity":"generator"},"blur":"ae"}`. Cada propriedade tem uma origem entre `generator`, `ae`, `premiere`, `captured`, `other` e `static`. Para blur use `none`, `ae`, `generator`, `captured` ou `other`. Registre paths, âncoras e máscaras como campos adicionais quando úteis. Evite animar novamente um movimento já renderizado.
- Adote intervalos `[start,end)` em quadros inteiros para a montagem. Posições de arquivo, loops e handles não entram na soma. Os campos `startTicks` e `endTicks` são strings exatas em ticks do Premiere, relativas ao início da sequência. Ajuste a origem para o conector. Calcule as posições de áudio em amostras desde o zero, arredondando o limite para cima uma vez. Não acumule durações arredondadas.

## Curvas

```bash
python3 scripts/curve.py --fps 30000/1001 --frames 152 179 --values 200 0 --bezier .4 0 .2 1
```

Faça a correspondência de uma propriedade escalar com curva cúbica monotônica. Use a velocidade com sinal e a influência em porcentagem de `outgoing` no primeiro keyframe e `incoming` no último. Preserve as alças opostas, confira a interpolação Bézier temporal e o gráfico. `peak.frameInterval` aponta o primeiro par de quadros com maior deslocamento. Experimente alinhar o corte ou o som a esse intervalo. Em trajetórias espaciais, molas ou overshoot, meça a trajetória por amostras e ajuste as tangentes separadamente. Não converta um vetor como se fosse uma opacidade. Confira em render.

## Do gerador ao Premiere

1. Para operações nativas, confirme primeiro se existem conectores autorizados e funcionais. Se disponíveis, consulte as skills `edit-after-effects-project` e `edit-premiere-project`. Verifique o projeto ativo e as dependências de composições compartilhadas. Em versões alternativas, duplique também as composições filhas que precisar alterar e troque o vínculo somente no corte novo.
2. Separe arquivos editáveis, fontes, registros, passes e áudio. Para movimentos que serão refeitos no AE, entregue arte registrada sem essa transformação, com alfa e sem blur embutido. Se um efeito depender de várias camadas, renderize o menor conjunto que mantém a aparência. Preserve resolução, cor, alfa e fps. Confira uma borda sobre preto e branco.
3. Para esse tipo de filme use uma composição filha por cena na V1 via Dynamic Link quando disponível. Um efeito só na composição geral pode faltar no Premiere. Para montagem de clipes, áudio e renders, considere [OTIO no Remotion](https://github.com/remotion-dev/skills/blob/main/skills/remotion-render/opentimeline.md). Verifique o suporte local. OTIO não recria curvas e efeitos React como propriedades nativas. Um MP4 é referência. Declare os componentes achatados.
4. Teste um corte e a primeira fronteira fracionária no destino. Após cada lote confira origem, intervalo, trilha, estado e mídia online. Se houver inserção parcial, leia a timeline e identifique o primeiro corte ausente antes de prosseguir pelo fluxo do conector. Não repita o lote inteiro.
5. Normalize a leitura independente de V1 para `{"fps":"30000/1001","size":[1920,1080],"cuts":[{"id":"01","start":0,"end":90},{"id":"02","start":90,"end":210}]}`. Identifique por origem lida e mapeada, nunca pelo índice presumido. Podem ser usados `startTicks` e `endTicks` exatos. Para checar o vínculo, informe também o mesmo campo `source` no item planejado e no observado. Trate transições sobrepostas, offsets de mídia e outras trilhas separadamente. Não fabrique uma leitura a partir do plano.

```bash
python3 scripts/film.py check PLAN.json --readback V1.json --summary
python3 scripts/film.py check PLAN.json --ae AE-SNAPSHOT.json --master '00 MASTER' --stem VO.wav --stem Music.wav --summary
```

Use as opções independentemente. `--ae` lê snapshot com `items`, composições e `layers` com `sourceId`, uma filha distinta por cena e cortes secos. Mapeia `source` ou `name` pelo nome da composição filha. Sinaliza composições compartilhadas no snapshot e camadas exclusivas da montagem. Examine ajustes e o estado individual do blur no host. O teste não confirma vínculos do Premiere. `--stem` aceita somente stems PCM inteiros e alinhados à duração da timeline. Um delta diferente de zero pede conferência e retorna 1. Falha de leitura ou inconsistência estrutural retorna 2. Confira os avisos criativos mesmo com código 0.

## Prova visual

Para uma decisão sutil, gere uma página offline com duas versões sincronizadas. A página inclui os dois quadros em PNG. Faça isso em uma pasta de revisão local e não envie a página sem autorização. Escolha o mesmo instante de conteúdo se o corte estiver alinhado.

```bash
python3 scripts/proof.py A.mp4 B.mp4 compare.html --frame 60 --title "A tela" --labels "Original" "Luz de tela"
```

O controle deslizante divide a imagem e as teclas A e B alternam o quadro inteiro. É uma prova espacial SDR. Avalie cadência, áudio e tremor em reprodução.

## Exportação

Teste no arquivo efetivamente entregue. Use `media-delivery-qc` com resolução, fps, áudio e especificação confirmados. Confira picos, cortes, pausas, sincronismo, primeiro e último quadros e trechos críticos em reprodução. Para conferir compressão de fontes SDR alinhadas com o mesmo conteúdo, enquadramento, cadência constante e cor compatível, rode também

```bash
python3 scripts/compare.py MASTER.mov REVIEW.mp4 --plan PLAN.json
```

`--plan` é opcional. O padrão mede quadro a quadro com libvmaf e [CAMBI em full reference](https://github.com/Netflix/vmaf/blob/master/resource/doc/cambi.md). `--every 6` permite triagem por amostra. Confira os quadros de menor VMAF e maior CAMBI adicional no master e no arquivo, inclusive em tamanho real. Os indicadores servem para localizar riscos. Não medem direção de arte, fidelidade da cor, áudio ou aprovação. Se o filtro faltar, registre a limitação e compare os quadros alinhados. Quando o áudio deveria ter sido copiado entre arquivos, confira também o hash do fluxo e o sincronismo.
