# Validação inicial de imagem para 3D

Teste em 08/12/2026 com a imagem fornecida pelo usuário: capivara sobre um carro de acampamento. Pipeline real de TripoSR na RTX 3050 Laptop 6 GB; sem inferência externa.

Geração: `data/models/3f930b85-ea99-426c-a82e-41b1a7bb0d55/`. O resultado e as entradas são locais e ignorados pelo Git.

| Saída | Triângulos | Vértices | Tamanho |
|---|---:|---:|---:|
| Principal | 3.000 | 9.000 | 289.288 bytes |
| LOD 1 | 1.500 | 4.500 | 145.284 bytes |
| LOD 2 | 750 | 2.250 | 73.280 bytes |
| Colisão convexa | 128 | — | GLB separado |

A malha original tinha 46.438 triângulos. A maior dimensão foi normalizada para 2 m, Y para cima, base em Y=0. A opção de faces marcadas divide os vértices por face, por isso o número de vértices é maior que numa malha com normais compartilhadas.

A etapa medida de reconstrução/exportação levou 21,5 s, após as importações e inicialização das dependências. O pico de memória alocada medido pelo PyTorch foi de 2.521 MB; esse número não representa toda a VRAM usada por drivers e outros aplicativos.

## Verificações concluídas

- Cinco testes automatizados passaram, cobrindo processamento de imagem, atlas anterior e exportação/reimportação de GLBs com cores, escala, LODs e ZIP.
- A interface foi usada para importar a imagem e disparar a reconstrução; mostrou progresso, prévia 3D e downloads.
- Godot 4.7.1 headless importou os três GLBs visuais e o GLB de colisão por GLTFDocument, instanciou as cenas e confirmou triângulos e cores nos vértices.
- JavaScript passou na verificação de sintaxe e `pip check` não encontrou dependências incompatíveis.

## Avaliação visual

O resultado recupera o volume geral do carro e da capivara, com faces de estilo low poly. Perde detalhes importantes do rosto, da estampa e dos acessórios. As costas são estimadas. É uma base experimental de modelagem, e não um asset final com fidelidade garantida.

Não foram validados desempenho em aparelho mobile, exportação de jogo para web/desktop, rig ou animações. Os GLBs são estáticos e os LODs/colisão precisam de configuração na cena.
