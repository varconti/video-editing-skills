# Uma revisão por montagem

Em uma revisão completa, use uma versão estável e uma nova pasta de trabalho privada. A partir da skill de produção, execute o que o briefing permitir.

```sh
python3 -B scripts/review_cut.py revisao.mp4 --out revisao-01
python3 -B scripts/review_cut.py revisao.mp4 --plan filme.json --music faixa-editada.wav --events efeitos.json --tail-frame 840 --expect-fps 30000/1001 --expect-size 1920x1080 --require-audio --out revisao-02
```

Use o segundo exemplo com as opções que couberem. A taxa, dimensão e entrada da cartela são valores ilustrativos. Use só requisitos confirmados e o mapa da mesma versão. Para considerar música, passe o [stem musical](../../sound-design/references/musica.md) já alinhado desde zero e `--plan` ou `--expect-fps`. Uma mix completa também contém sons de interface e voz que podem confundir a medição. Informe `--events` somente com o mapa de efeitos correspondente. Sem trilha separada, o comando continua com o som da mídia na revisão das emendas e na medição técnica.

1. Abra `index.html` gerado na pasta da revisão. O arquivo reúne os tempos musicais, as [janelas de atividade](ritmo.md), as [emendas](../../media-delivery-qc/references/cortes.md) e os [dados técnicos](../../media-delivery-qc/SKILL.md). Ele contém informações internas do filme e remete a pranchas privadas.
2. Confira imagem, ataques e timing do lado da emenda. Veja e ouça a versão em tempo real. Em um trecho com dúvida de entendimento, siga também a [leitura cega](leitura-cega.md). Diferencie ocorrência técnica, decisão editorial e restrição confirmada. Preserve as versões aprovadas.
3. Saída 0 significa medições realizadas sem divergência dos requisitos explícitos. Saída 1 significa divergência técnica e mantém o relatório. Saída 2 significa revisão incompleta. Confira o erro e rode em pasta nova. Para conferir codecs e canais, use o verificador técnico. Ele analisa a primeira pista de vídeo que não seja capa e a primeira de áudio. Para as demais, inventarie o arquivo com `ffprobe -v error -show_streams -of json revisao.mp4` e faça medições separadas. Por exemplo, `ffmpeg -nostdin -i revisao.mp4 -map 0:a:1 -af ebur128=peak=true -f null -` mede o volume da segunda pista de áudio. Confira o idioma e o conteúdo ouvindo a pista selecionada. Informe quais faixas foram verificadas.

Na revisão editorial, assista à passagem com o plano anterior e o seguinte. Uma dúvida em um quadro isolado pode se resolver no decorrer da ação. Confira o trecho corrido antes de adicionar uma explicação. Se houver disputa de atenção, teste tirar o reforço visual mantendo o áudio, depois tirar o efeito sonoro mantendo a imagem. Compare a compreensão, o ritmo e a emoção em volume equivalente. Uma pausa pode dar peso à fala ou permitir que o público descubra o resultado.

Para correção específica, exportação isolada ou comparação entre versões, use diretamente a ferramenta pertinente. O relatório conjunto não modifica o projeto, divulga conteúdo ou aprova material.
