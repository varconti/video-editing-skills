# Video Editing Skills

Quatro skills em português para editar vídeo com o Codex. Comece pela etapa em que você está. Dá para planejar o filme inteiro, encontrar uma emenda ruim ou ajustar uma única tarja.

| Skill | Quando usar | Exemplo de resultado |
| --- | --- | --- |
| [video-production-workflow](skills/video-production-workflow/SKILL.md) | Roteiro, direção de arte, storyboard, animatic e motion design | Mapa por quadro, prancha de cenas e comparação visual |
| [sound-design](skills/sound-design/SKILL.md) | Editar no ritmo da música e sincronizar efeitos | Mapa de batidas, busca no seu acervo e mix de teste |
| [premiere-remotion-editor](skills/premiere-remotion-editor/SKILL.md) | Montar entrevistas, demos e cortes para redes sociais | Plano de edição, legendas SRT e tempos para animar palavras |
| [media-delivery-qc](skills/media-delivery-qc/SKILL.md) | Conferir um arquivo antes da entrega | Relatório de som, imagem, emendas e trechos para assistir |

## Instalação no Codex

Abra uma pasta de projeto. Com Node.js e Git instalados, execute na raiz do projeto ou peça ao Codex para executar.

```sh
npx skills add varconti/video-editing-skills -a codex --skill video-production-workflow sound-design premiere-remotion-editor media-delivery-qc
```

O comando usa a [CLI da Vercel](https://github.com/vercel-labs/skills) no escopo do projeto. Revise o destino e preserve versões locais personalizadas. Mantenha as pastas lado a lado para a revisão integrada. Se o Codex ainda não listar as skills, abra outra conversa no mesmo projeto.

### O que instalar para rodar os scripts

Os guias funcionam como referência de edição. Para medir o vídeo e o áudio, use **Python 3.11 ou superior**, **FFmpeg** e **ffprobe** no PATH. Um ambiente Python isolado evita misturar dependências de projetos. Para NumPy e OpenCV, faça o seguinte em macOS ou Linux.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install numpy opencv-python-headless
ffmpeg -version
ffprobe -version
```

No Windows, use `py -3 -m venv .venv` e chame `.venv\Scripts\python.exe` diretamente. Os testes desta versão foram feitos no macOS. Em um clone completo, `python -m pip install -r requirements.txt` instala as duas bibliotecas acima.

| Recurso opcional | Requisito |
| --- | --- |
| Transcrever fala | [whisper.cpp](https://github.com/ggml-org/whisper.cpp), executável `whisper-cli` e modelo multilíngue indicado por `--model` ou `WHISPER_MODEL` |
| Trocar cortes e pistas PCM | `python -m pip install opentimelineio` e suporte do editor ao formato escolhido |
| Comparar compressão | FFmpeg com libvmaf e CAMBI |
| Animar ou editar em um aplicativo | Projeto do gerador ou aplicativo instalado e, para controle direto, integração local autorizada |
| Pesquisar lançamentos | What Ships via integração disponível ou curl, usando somente termos públicos |

As skills não instalam softwares, conectores, modelos ou bancos de mídia. Você pode revisar um MP4 local sem Adobe, Remotion ou conta de serviço. Guarde gravações, transcrições, catálogos e relatórios fora de repositórios públicos. Os relatórios podem incluir quadros do filme e caminhos de origem.

## Experimente com um corte

Coloque um vídeo de teste chamado `corte.mp4` na pasta do projeto. Peça ao Codex

> Use $video-production-workflow para revisar corte.mp4. Confira as emendas, a leitura dos textos e os momentos em que áudio e imagem saem de sincronia. Mostre os timecodes mais importantes. Preserve o arquivo original.

Para gerar o painel diretamente, com o ambiente ativado e as quatro skills instaladas no projeto, rode

```sh
python -B .agents/skills/video-production-workflow/scripts/review_cut.py corte.mp4 --out revisao-01
```

Em um clone do GitHub, troque `.agents/skills/` por `skills/`. Abra `revisao-01/index.html` e confira os trechos no vídeo com som. Use uma nova pasta na próxima revisão. O painel orienta a inspeção e não substitui a aprovação editorial.

## Outros pedidos para começar

- **Motion** · “Use $video-production-workflow para montar um storyboard de oito segundos em três planos. Mostre o produto em ação antes da assinatura.”
- **Som** · “Use $sound-design para mapear as viradas de trilha.wav. Sugira onde deixar a voz sozinha e onde um efeito ajudaria.”
- **Montagem** · “Use $premiere-remotion-editor para propor um corte de 45 segundos da entrevista. Preserve as falas literais e mostre os tempos da fonte e da sequência.”
- **Entrega** · “Use $media-delivery-qc para conferir se o arquivo tem 1920 × 1080, 30 fps e áudio estéreo. Sinalize possíveis congelamentos e intervalos de silêncio.”

## Guias

Consulte os [15 tratamentos de motion](skills/video-production-workflow/references/linguagens.md), o [mapa de cenas](skills/video-production-workflow/references/tools.md), o [mapa musical](skills/sound-design/references/musica.md), a [decupagem](skills/premiere-remotion-editor/references/workflow.md) e a [revisão de emendas](skills/media-delivery-qc/references/cortes.md). As referências externas estão identificadas nos guias. A edição pública inclui exercícios e ferramentas, sem acervos, presets comerciais ou dados de produções.
