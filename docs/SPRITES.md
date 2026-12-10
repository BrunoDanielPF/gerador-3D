# Sprite Atelier

Estúdio local de pixel art a partir de uma imagem de referência. Backend Python/FastAPI, interface no navegador e refinamento opcional com Stable Diffusion na GPU NVIDIA. Não usa API da OpenAI, chave de API ou inferência na nuvem.

## Iniciar no Windows

Na pasta do projeto, execute no PowerShell:

```powershell
./instalar.ps1
./iniciar.ps1
```

Abra http://127.0.0.1:8765. O instalador cria `.venv` e instala PyTorch 2.8 com CUDA 12.6 sem alterar o Python global. As versões verificadas das dependências estão em `requirements-lock.txt`. Hardware encontrado durante a implementação: RTX 3050 Laptop com 6 GB de VRAM. O servidor atende apenas em localhost.

## Fluxo

1. Importe PNG, JPG ou WebP, ou abra o exemplo de pixel art feito à mão.
2. Arraste um retângulo sobre cada elemento. A detecção automática encontra regiões conectadas em imagens com fundo uniforme/transparente; não identifica semanticamente personagens nem separa partes que se tocam. Para trocar a seleção inicial da imagem inteira, basta desenhar o primeiro recorte.
3. Nomeie os elementos. Escolha tamanho dos quadros, cores, FPS e movimentos.
4. Gere a coleção e baixe o ZIP completo ou o ZIP de cada elemento, com PNGs individuais, atlas PNG transparente, prévia GIF e metadados JSON.

O arquivo JSON informa coordenadas dos frames, duração, linha da animação, FPS, indicação de loop e configurações usadas. Cada linha do atlas corresponde a um movimento; cada coluna a um quadro. Pular é uma sequência de execução única. As demais são loops.

## Dois métodos

**Recorte fiel:** não usa IA nem GPU. Reduz a imagem à grade de pixels e paleta selecionadas. Respiração, balanço, pulo e pulso usam transformações geométricas do recorte; preservam seus detalhes dentro da resolução escolhida. A redução de cores e tamanho pode descartar detalhes.

**Refinamento por IA na GPU:** usa o recorte animado como guia de image-to-image, em 512 × 512, com seed fixa e intensidade baixa. O resultado volta para a grade de pixels com a silhueta alfa original. O controle de preservação mistura os pixels originais ao refinamento (85% por padrão) e ancora as cores à paleta da referência para limitar alterações de identidade. Esse percentual é um peso de mistura, não uma medida de qualidade ou semelhança. Em 100%, a referência prevalece totalmente. Processa um quadro por vez, com FP16, attention slicing, VAE slicing e CPU offload para reduzir VRAM. Não oferece fallback silencioso para CPU quando CUDA está indisponível.

No primeiro uso, baixa vários GB de pesos de `stable-diffusion-v1-5/stable-diffusion-v1-5` para o cache do Hugging Face do usuário. Depois, pode usar o cache offline. As imagens de referência não são enviadas ao Hugging Face. O filtro de conteúdo padrão do modelo permanece ativo. Os pesos têm licença CreativeML Open RAIL-M; consulte a licença do modelo antes de distribuir pesos ou integrar em outro produto.

Os movimentos desta versão são transformações do recorte, não animação esquelética. O refinamento não inventa uma caminhada/ataque com articulações controladas e não garante identidade perfeita ou consistência temporal. Para adicionar essas animações com alta fidelidade, a próxima etapa é implementar rig/poses, condicionamento de identidade e revisão quadro a quadro. Uma imagem única não informa como são as partes ocultas do personagem.

## Configurações locais

- Entradas: `data/assets/`.
- Coleções, registros e configurações: `data/jobs/`.
- Esses diretórios são ignorados pelo Git. Apagar uma pasta de job remove aquela coleção.
- É possível cancelar uma geração; uma operação de carregamento/download já iniciada precisa terminar antes que o cancelamento seja aplicado.
- Só uma geração é aceita por vez para evitar concorrência pela VRAM.
- Ao reiniciar o servidor, uma geração interrompida é marcada como falha ao consultá-la. A última coleção concluída reaparece na interface do mesmo navegador.
- Use `SPRITE_MODEL` para apontar para um diretório local ou repositório compatível com `StableDiffusionImg2ImgPipeline`, em formato safetensors. Modelos SDXL/Flux não são compatíveis com esse adaptador.
- Sem internet: depois de baixar os pesos, defina `$env:HF_HUB_OFFLINE = '1'` antes de iniciar.

## Verificação

```powershell
./.venv/Scripts/python.exe -m pytest -q
node --check web/app.js
./.venv/Scripts/python.exe scripts/verify_gpu.py
```

Os testes cobrem remoção de fundo sem destruir detalhes internos, respeito ao alfa existente, detecção de elementos, movimentos, exportação de uma coleção de múltiplos elementos, validação de entrada e falhas explícitas da IA. `verify_gpu.py` executa um refinamento real com o modelo local e salva o resultado em `data/gpu-verification/` (no primeiro uso baixa os pesos). A qualidade visual de uma referência real precisa de revisão humana.

## Referências técnicas

- https://pytorch.org/get-started/locally/
- https://huggingface.co/docs/diffusers/en/using-diffusers/img2img
- https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5
