# Decupagem com os scripts locais

Execute os comandos a partir da pasta desta skill. Troque os exemplos pelos arquivos locais correspondentes e guarde os resultados na pasta da produção. Os scripts exigem Python 3, FFmpeg e ffprobe disponíveis no PATH. Apenas a transcrição exige também o executável `whisper-cli` do [whisper.cpp](https://github.com/ggml-org/whisper.cpp) e um modelo compatível. Para português use um modelo multilíngue. Indique o caminho ao arquivo com `--model` ou na variável de ambiente `WHISPER_MODEL`. Esses programas e modelos são externos à skill.

## Conhecer a mídia

```sh
python3 scripts/editor-media.py inspect bruto.mp4
python3 scripts/editor-media.py transcribe bruto.mp4 fala-01 --language pt --model modelos/ggml-base.bin
```

Use o idioma da fonte. A pasta de transcrição precisa ser nova. O processo extrai áudio mono PCM a 16 kHz e grava áudio, log, `transcript.srt` e `transcript.json` localmente. Mantenha todos esses arquivos privados. Sem reconhecimento local de fala, use a transcrição fornecida e informe se faltarem os tempos de palavras.

## Decidir os cortes

Crie um arquivo `plano.json` para uma única fonte em velocidade normal. Os tempos são segundos contados a partir de zero. O ponto de saída é exclusivo. O exemplo concatena dez segundos e mais cinco com uma pausa descartada entre eles.

```json
{
  "fps": 30,
  "source_duration_seconds": 120,
  "segments": [
    {"source_in_seconds": 10, "source_out_seconds": 20, "timeline_in_seconds": 0},
    {"source_in_seconds": 35, "source_out_seconds": 40, "timeline_in_seconds": 10}
  ]
}
```

`fps` admite um número ou uma fração como `"30000/1001"`. O programa verifica intervalos de origem e continuidade na montagem. Para velocidade variável, várias fontes ou sobreposições, use o mapa efetivo da sequência. Este arquivo é diferente do mapa de cenas usado pela revisão visual das emendas.

```sh
python3 scripts/editor-media.py check-plan plano.json
python3 scripts/editor-media.py captions fala-01/transcript.json plano.json legendas-01
```

Passe o JSON completo com tempos de tokens do whisper.cpp, gerado com `-ojf`. A pasta nova recebe `captions.srt`, `words-edit.json` no tempo da montagem, `words-clip-N.json` no tempo local de cada clipe e `review.json` com palavras de confiança baixa. Ouça as emendas, confira as palavras sem duração agrupadas com vizinhas e corrija nomes, pontuação e números. A segmentação por espaços funciona melhor em idiomas como português e inglês.

## Montar no editor

Use o conector do Premiere já disponível e valide as operações anunciadas para a versão em execução. Se o backend for UXP ou CEP, confira a conexão e releia o projeto após qualquer troca de backend. Nunca reproduza uma edição de resultado incerto sem verificar antes o estado da sequência. Confirme os tempos reais e refaça as legendas se necessário. Os comandos acima preparam mídia e legendas. A montagem, as inserções e a exportação exigem acesso separado ao editor e aos recursos de animação.
