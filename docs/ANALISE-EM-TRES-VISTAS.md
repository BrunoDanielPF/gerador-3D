# Análise de posições em três vistas

## Escopo

Este ciclo melhora a captura e a validação das posições. A pintura fica para
uma etapa posterior, conforme solicitado. A geometria e os pixels de textura
da geração integrada foram comparados com a versão anterior e ficaram idênticos.

## O que mudou

O detector de traços agora pode retornar o centro dos pixels escuros, área,
proporção e contraste de cada componente dentro da máscara prevista da cabeça.
A análise lateral usa uma proporção mais alongada para evitar confundir a
narina arredondada com um olho fechado. No caso de teste, a lateral direita
passou de dois candidatos para um. Isso é uma heurística para este estilo,
sem garantia de reconhecimento semântico em outros personagens.

Cada olho é observado na frente, na vista frontal em 3/4 correspondente e na
lateral. Candidatos ambíguos são recusados, em vez de escolher um traço apenas
porque combina com a previsão 3D. O ajuste testa também a estabilidade da
triangulação e a separação angular das câmeras.

Para cada vista, são calculadas duas previsões usando somente as outras duas:

- Ponto livre, sem obrigá-lo a ficar na malha: revela desacordo entre imagens,
  características detectadas e câmeras ajustadas.
- Ponto na superfície visível: mostra a restrição adicional da malha atual.

A imagem omitida não participa desses ajustes. As características e as
câmeras, porém, vêm deste mesmo conjunto de desenhos; isso não equivale a uma
avaliação externa de precisão 3D.

## O que a terceira vista revelou

Fonte de diagnóstico: `eb5388d5-851f-4abe-8443-8a6890a28a4e`.

| Olho / lateral omitida | Erro da previsão livre | Erro da previsão restrita à superfície |
| --- | --- | --- |
| Correspondência `front_left` → lateral esquerda | 24,22 px | 48,25 px |
| Correspondência `front_right` → lateral direita | 19,92 px | 45,90 px |

Os dois pontos obtidos com três vistas têm resíduos menores no próprio ajuste,
mas falham no teste de prever cada vista omitida. A classificação é
`view_or_feature_inconsistency`: não é possível atribuir o erro exclusivamente
à profundidade. As câmeras do objeto inteiro e dos recortes da cabeça foram
ajustadas separadamente; os desenhos e os traços também podem ser inconsistentes.

O relatório preserva as alternativas e os erros por vista. Na visualização:

- Verde: centro observado do traço.
- Rosa: ponto ajustado à superfície usando as observações disponíveis.
- Azul: previsão livre a partir das outras duas vistas.

As regiões globais foram ampliadas para facilitar a leitura dos detalhes.
Os valores JSON continuam nas coordenadas das imagens de 512 px, sem confundir
os pixels do recorte ampliado em 3/4 com os pixels da vista do objeto inteiro.

## Hipótese de deslocamento da câmera local

Foi testada somente uma translação no plano da imagem, mantendo o resto fixo.
Ela usa um único traço e não pode validar uma câmera por si só.

| Vista local | Erro inicial do traço previsto por frente+lateral | IoU inicial do contorno | IoU após deslocamento completo |
| --- | --- | --- | --- |
| Frente 3/4 esquerda | 44,88 px | 0,8616 | 0,7097 |
| Frente 3/4 direita | 39,09 px | 0,8476 | 0,7034 |

O deslocamento completo zera o erro desse único traço, mas piora muito o
contorno. Um quarto do deslocamento reduz o erro do ponto em 25%, com perda
de aproximadamente 0,90 e 1,81 ponto percentual de IoU. Mesmo essas variantes
não foram aplicadas: falta validação por outros traços independentes.

Decisão: não corrigir câmeras nem geometria automaticamente com base em um
único olho. O teste agora torna esse compromisso explícito.

## Reavaliação do ajuste de profundidade anterior

Controle: `1dbde955-c97e-4d55-97f2-342f33b089c6`.
Deformação suave: `380e9ee4-8c97-45f0-9cdc-e33dc15d1f70`.

| Correspondência | Erro médio normalizado na superfície, três vistas: controle | Variante deformada |
| --- | --- | --- |
| `front_left` | 0,100662 | 0,094103 |
| `front_right` | 0,101327 | 0,088984 |

O ganho médio nessa avaliação é de aproximadamente 9,4%, menor que os 16%
medidos antes com duas vistas. As previsões livres das laterais permanecem
iguais, pois elas dependem das imagens/câmeras e não da geometria. Os dois
casos continuam reprovados pelos limites de consistência.

Isso não invalida a medição anterior; limita seu alcance. A deformação segue
experimental e não foi ativada automaticamente.

## Integração e verificações

Geração completa: `dbb9145b-a266-474e-9a1d-83337cf9e2a3`, disponível em
`http://127.0.0.1:8766/?model=dbb9145b-a266-474e-9a1d-83337cf9e2a3`.
Pipeline de 162,6 s e pico CUDA de 2.514 MiB, nesta execução com cache local.
Os dois olhos têm três observações; o limite de consistência não foi satisfeito,
e nenhuma deformação foi aplicada. A reconstrução neural e os pixels do atlas
principal são exatamente iguais aos da geração de comparação.

Prévia, relatório JSON finito, URLs e ZIP foram conferidos. A interface mostrou
as cinco imagens de comparação e os dois olhos com três observações, sem erros
de console no percurso testado. O Godot importou
8.000 / 4.000 / 2.000 triângulos e a colisão de 124 triângulos. 36 testes
automatizados passaram, incluindo previsão de vista omitida, recusa de um
traço conflitante, câmeras degeneradas e a falsa aprovação por um único ponto.

Evidências:

- `data/experiments/three-view-tracks-v2/`: relatório e imagem da análise.
- `data/experiments/three-view-depth-validation/comparison.json`: reavaliação
  do controle e da deformação, com relatórios completos nas subpastas.
- `data/experiments/three-view-tracks-integration/result.json`: integração real.

Reprodução em cache:

```powershell
.\.venv\Scripts\python.exe scripts/analyze_feature_tracks.py eb5388d5-851f-4abe-8443-8a6890a28a4e --output data/experiments/three-view-tracks-v2
```

## Próximo foco nas posições

Acrescentar características estáveis e delimitar melhor as peças para calibrar
as vistas em conjunto, preservando contornos. Separar testes de posição dos
testes de aparência. Aumentar a intensidade de deformação para compensar uma
câmera ou correspondência incerta não resolve a causa.

O caso de pintura da roda foi registrado separadamente em
[Pintura por elemento](PINTURA-POR-ELEMENTO.md), sem aplicar mudanças de cor.
