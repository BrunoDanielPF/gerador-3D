# Componentes de terceiros

Forma Local integra motores e bibliotecas externos. O aplicativo, seus
refinamentos e sua interface não constituem um modelo fundacional próprio.
Os pesos e os checkouts dos motores não são redistribuídos neste repositório.

| Componente | Uso | Fonte e termos |
| --- | --- | --- |
| TripoSR | Reconstrução de uma imagem | [Código e licença](https://github.com/VAST-AI-Research/TripoSR), [pesos](https://huggingface.co/stabilityai/TripoSR) |
| Hunyuan3D-2 / 2mv | Geometria experimental | [Código](https://github.com/Tencent-Hunyuan/Hunyuan3D-2), [licença dos pesos na revisão usada](https://huggingface.co/tencent/Hunyuan3D-2mv/blob/3a761b539b29fe4ff64714813aa9560fd66f5de0/LICENSE) |
| Grounding DINO Tiny | Detecção de partes | [Modelo](https://huggingface.co/IDEA-Research/grounding-dino-tiny) |
| SAM ViT Base | Segmentação de regiões | [Modelo](https://huggingface.co/facebook/sam-vit-base) |
| rembg / U²-Net | Remoção de fundo | [Projeto](https://github.com/danielgatis/rembg) |
| Three.js 0.180.0 | Visualizador no navegador | MIT; [aviso incluído](web/vendor/three/LICENSE.txt) |
| Manifold | Redução e validação de superfícies fechadas | [Projeto](https://github.com/elalish/manifold) |
| embreex | Interseção local de raios para transferência de normais | [Pacote e termos](https://pypi.org/project/embreex/) |

Os instaladores fixam os commits dos motores e as dependências Python;
os workers fixam as revisões dos pesos Hunyuan. Consulte os termos de cada
componente, inclusive dos pesos, antes de utilizá-lo ou distribuir resultados.
Nenhuma licença deste aplicativo substitui os termos dos componentes externos.

Este inventário cobre os principais componentes e não é um inventário completo
das dependências transitivas. O manifesto npm existente declara ISC para o
projeto; ainda não há um arquivo LICENSE próprio na raiz.

[Inventário dos pacotes Python consultados](docs/INVENTARIO-PYTHON.md). As fontes das referências CC0 e suas revisões estão no [protocolo de validação](docs/VALIDACAO-BETA.md).
