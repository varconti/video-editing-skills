# Projetos editáveis e entrega entre ferramentas

Crie uma pasta por versão. Preserve o arquivo de edição, fontes, arte em camadas, registros de âncoras, passagens com alfa, trilhas e prévias. Não inclua mídia privada na pasta da skill ou em um repositório público. Os modelos de aplicativos e os conectores são externos.

- Para Remotion, prefira o projeto existente. Use o quadro da composição para amostrar movimento. Teste uma imagem intermediária, a entrada e a saída antes do render completo. Evite depender de um relógio de navegador.
- Para Motion Canvas, amarre os eventos da narração aos marcadores e confira o mesmo evento no render. Em HTML com GSAP, torne a timeline navegável. Procure um quadro em ordem inversa e confirme a mesma pose.
- Para Three.js ou Blender, construa a forma a partir de vistas autorizadas. Defina escala por uma medida conhecida. Compare silhueta frontal e lateral antes de polir reflexos. Com partículas, use uma semente estável e teste quadro, avanço e retorno. Veja o [exemplo em Three.js](linguagens.md).
- Para um letreiro sobre vídeo, preserve texto, formas e máscara separáveis. Exporte uma prova com alfa, sobreponha a preto e branco e inspecione bordas. Uma tarja renderizada precisa do projeto-fonte para trocar a grafia.

## Intercâmbio OTIO

Use cortes secos com mídia renderizada válida no disco, mesma resolução, pixels quadrados, sem rotação, fps constante, timecode e PTS iniciando em zero. Defina `media` em cada cena com o caminho do arquivo absoluto ou relativo ao JSON do plano. Use `sourceIn` em quadros para recortes. Informe os stems de timeline inteira como arquivos PCM separados. O áudio embutido é ignorado. Ative o ambiente Python com OpenTimelineIO e use um arquivo de saída novo.

```sh
python3 scripts/otio_bridge.py export plano.json montagem.otio --stem voz.wav --stem trilha.wav
python3 scripts/otio_bridge.py check plano.json montagem.otio --stem voz.wav --stem trilha.wav
```

Repita os mesmos stems na mesma ordem. O arquivo contém referências locais absolutas, então relacione de novo as mídias se mover o projeto. A validação cobre a estrutura gerada pelo script. Confirme a importação no destino por uma leitura independente da sequência. Para camadas e curvas ajustáveis, verifique os recursos nativos do editor.

## Revisão Adobe

Antes de alterar uma composição, verifique a árvore de pré-comps, o uso em versões compartilhadas, fontes ausentes e mídia offline. Depois confira expressões, cortes de texto, início e fim de máscaras e a imagem dentro do editor de destino. Consulte o [mapa e a conferência](tools.md).
