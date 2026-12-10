# Refinamento de fidelidade

## Diagnóstico

O primeiro resultado perdia detalhes em três etapas: a representação neural TripoSR já produzia geometria e cores aproximadas; a redução de 46 mil para 3 mil triângulos diminuía os pontos disponíveis para cores; e as normais por face deixavam o acabamento muito fragmentado. Aumentar apenas o número de polígonos não recuperaria olhos, estampas e contornos que não estavam na representação de cores.

## Mudanças implementadas

- Reconstrução padrão 192³, mantendo o orçamento da malha final independente da resolução de reconstrução.
- Atlas UV com xatlas e rasterização das posições da superfície. As cores neurais são amostradas por texel, sem depender somente dos vértices simplificados.
- Ajuste automático de câmera a partir da silhueta e cores gerais. Projeção da referência com teste de profundidade, máscara alfa e atenuação em superfícies rasantes. A projeção não é aplicada às costas por simples coordenada de tela.
- Projeção desativada se o ajuste de silhueta ficar abaixo de 0,55 IoU. Isso é um limiar de alinhamento, não uma avaliação de qualidade 3D.
- GLBs com textura incorporada, material não metálico e normais suaves por padrão.
- Texturas menores nos LODs e malha densa separada para comparação.
- Botão de vista da imagem para conferir o alinhamento; órbita continua disponível para identificar distorções.

## Teste com a capivara

Antes: `data/models/3f930b85-ea99-426c-a82e-41b1a7bb0d55/`.

Depois: `data/models/56524f8c-81d3-4299-9ee8-6de78ce143c5/`.

| Propriedade | Antes | Depois |
|---|---:|---:|
| Triângulos principais | 3.000 | 3.000 |
| Aparência | Cores nos vértices | UV + projeção visível |
| Texturas nos LODs | — | 1024 / 512 / 256 px |
| GLB principal | 289.288 bytes | 1.194.232 bytes |
| Erro médio RGB na vista de referência | 0,2089 | 0,0435 |
| Sobreposição de silhueta na mesma vista | 0,8846 | 0,8845 |

A redução do erro de cor foi de 79,2% nos pixels comuns de primeiro plano, renderizando os GLBs reais com a mesma câmera e sem iluminação. Essa medida favorece a vista usada na projeção e não é um teste independente: **não significa 79,2% de melhoria da geometria ou de todos os ângulos**. A silhueta praticamente não mudou. Olhos, boca, estampa e acessórios aparecem muito mais próximos da referência, mas o volume ainda apresenta distorções.

Artefatos locais: `data/comparacao-refinamento.png` e seu JSON com as medidas. O teste real levou 36,2 s na etapa medida após as importações, com pico PyTorch de 2.521 MB. O desempenho não foi medido em dispositivos de jogo.

## Próximas melhorias com maior impacto

1. **Geometria:** comparar um reconstrutor mais forte com TripoSR na mesma imagem e com vistas laterais/traseiras. Aumentar a resolução de marching cubes somente amostra com mais densidade a mesma representação neural; não cria os detalhes ausentes.
2. **Referências adicionais reais:** adicionar vistas coerentes do mesmo objeto para reduzir ambiguidades. O backend atual recebe uma imagem; simplesmente alimentar imagens diferentes separadamente no TripoSR não equivale a reconstrução multivista.
3. **Separação semântica e rig:** carro, rodas, capivara e acessórios precisam ser modelados/separados com pivôs antes de animações independentes.
4. **Materiais:** desenvolver textura em múltiplas vistas e separação de iluminação/albedo. A projeção atual preserva a arte visível, mas também preserva suas sombras pintadas e pode esticar em geometrias incorretas.

No ciclo de textura, Hunyuan3D-2/2mini foi identificado como candidato para geometria, mas ainda não havia sido validado. O projeto oficial informa cerca de 6 GB para forma e 16 GB para o conjunto forma + textura, portanto o pipeline completo não podia ser presumido compatível com esta GPU. O ciclo seguinte avaliou especificamente o 2mini Turbo com offload e texturização própria: consulte `EXPERIMENTOS-GEOMETRIA.md` para resultados e limites. Essa avaliação não valida o pipeline completo de texturas Hunyuan.

Fontes técnicas:

- TripoSR / baking de textura: https://github.com/VAST-AI-Research/TripoSR/blob/main/tsr/bake_texture.py
- Hunyuan3D-2 oficial: https://github.com/Tencent-Hunyuan/Hunyuan3D-2
