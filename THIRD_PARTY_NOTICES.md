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

## Revisões de código e pesos

| Artefato conferido | Declaração ou pendência |
| --- | --- |
| [Código TripoSR](https://github.com/VAST-AI-Research/TripoSR/blob/107cefdc244c39106fa830359024f6a2f1c78871/LICENSE) e [pesos](https://huggingface.co/stabilityai/TripoSR/blob/5b521936b01fbe1890f6f9baed0254ab6351c04a/README.md) | MIT |
| [Código Hunyuan](https://github.com/Tencent-Hunyuan/Hunyuan3D-2/blob/f8db63096c8282cb27354314d896feba5ba6ff8a/LICENSE), pesos [Mini](https://huggingface.co/tencent/Hunyuan3D-2mini/blob/f90a0f7df7d5e6f71109cf333f6a95a0ae3194a6/LICENSE) e [2mv](https://huggingface.co/tencent/Hunyuan3D-2mv/blob/3a761b539b29fe4ff64714813aa9560fd66f5de0/LICENSE) | Tencent Hunyuan 3D 2.0 Community License |
| [SAM](https://huggingface.co/facebook/sam-vit-base/blob/70c1a07f894ebb5b307fd9eaaee97b9dfc16068f/README.md), [Grounding DINO](https://huggingface.co/IDEA-Research/grounding-dino-tiny/blob/a2bb814dd30d776dcf7e30523b00659f4f141c71/README.md) e [DINO ViT-B/16 no cache](https://huggingface.co/facebook/dino-vitb16/blob/f205d5d8e640a89a2b8ef0369670dfc37cc07fc2/README.md) | Apache-2.0 nas fichas. A presença no cache não comprova uso em cada execução. |
| [U²-Net fornecido pelo rembg](https://github.com/danielgatis/rembg/releases/tag/v0.0.0) | Arquivo local compatível com a soma esperada pelo carregador. Confirmar os termos específicos dos pesos ONNX antes da distribuição. |

Os dois arquivos de licença dos pesos Tencent consultados têm SHA-256 `e5e6e2041e18326d82cd105a1b9404e36db55263dd9d42d4989f917c2501b67b`. O arquivo local `u2net.onnx` tem SHA-256 `8d10d2f3bb75ae3b6d527c77944fc5e7dcd94b29809d47a739a7a728a912b491`.

## Pendências de publicação

- As seções 1, 3 e 5 da [licença 2mv](https://huggingface.co/tencent/Hunyuan3D-2mv/blob/3a761b539b29fe4ff64714813aa9560fd66f5de0/LICENSE) delimitam o território, a distribuição e o uso dos resultados. União Europeia, Reino Unido e Coreia do Sul ficam fora do território indicado. A seção 5(c) inclui a exibição de resultados. Revisar também mídias já disponíveis em repositórios públicos, a viabilidade de acesso por território, os avisos e a entrega dos termos. Verificar a política de uso, os critérios comerciais da seção 4 e as condições de uso de resultados para treinamento antes de qualquer oferta externa.
- O [inventário Python](docs/INVENTARIO-PYTHON.md) acompanha inclusive dependências indiretas ativas no Windows. Para reproduzir, executar `python scripts/beta_inventory.py` no ambiente instalado. A análise de metadados não cobre todos os binários incorporados. Revisar empacotamento do PyMeshLab, runtime MSVC, CUDA e componentes nativos antes de distribuir um instalador com binários.
- O manifesto npm declara ISC. A raiz ainda não contém licença própria. Registrar a decisão do titular sobre os direitos do aplicativo e conferir autorização das imagens de exemplo. As fontes das referências CC0 e suas revisões estão no [protocolo de validação](docs/VALIDACAO-BETA.md).

## Conferência das mídias versionadas

O [inventário](docs/experimentos/media.json) identifica 382 arquivos por caminho e SHA-256. Há 381 conteúdos distintos e 17 arquivos referenciados diretamente pelo README. A comparação do baú aparece em dois diretórios com o mesmo conteúdo. O inventário cobre arquivos de mídia rastreados na árvore atual. Histórico, material externo e mídias embutidas exigem conferência separada.

A revisão de origem e permissão de distribuição permanece pendente para os 382 caminhos. Executar `python scripts/beta_media.py` para detectar divergências. Após conferir as mudanças, atualizar com `--write`. Para cada autorização documentada, registrar em [media-approvals.json](docs/experimentos/media-approvals.json) uma chave com o caminho e um objeto com `sha256`, `source`, `terms` e `approval` contendo a referência à decisão. A opção `--require-reviewed` retorna erro quando faltam registros ou quando o conteúdo mudou. Essa verificação confirma preenchimento e correspondência dos arquivos. A análise dos termos permanece manual.
