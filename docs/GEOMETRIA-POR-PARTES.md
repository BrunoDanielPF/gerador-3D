# Geometria por partes

O ajuste experimental desloca vértices da superfície existente. Cada orelha e cada grupo lateral de bigodes pode receber uma correção diferente. O focinho, o chapéu e o ornamento superior têm regiões próprias. As regiões são estimadas a partir das detecções, da posição dos olhos e das proporções da cabeça. Não há criação de fios, ossos ou objetos separados.

![Gato, capivara, pescador e baú sem pintura, com deslocamento em laranja](images/part-geometry/compare.png)

A última coluna destaca os deslocamentos no nível principal. A intensidade laranja cresce com a raiz quadrada da distância percorrida pelo vértice e satura em 0,6% da altura do modelo. As duas primeiras colunas usam a mesma câmera, escala e iluminação.

## Comparação com a exportação adaptativa

Cada link abre as oito vistas com a referência original. A métrica conta pixels que pertencem a apenas uma das duas silhuetas, somados nos oito quadros de 800 × 800 do nível principal. Quanto menor o total, melhor o encaixe do contorno externo.

| Modelo | Antes | Depois | Redução do erro | Ajustes aceitos no nível principal |
|---|---:|---:|---:|---|
| [Gato](images/part-geometry/cat.png) | 145.049 | 144.843 | 0,14% | Uma orelha, ornamento e dois grupos de bigodes |
| [Capivara](images/part-geometry/capy.png) | 135.960 | 135.701 | 0,19% | Uma orelha e focinho |
| [Pescador](images/part-geometry/fisher.png) | 202.851 | 201.820 | 0,51% | Chapéu |
| [Baú](images/part-geometry/chest.png) | 196.789 | 196.789 | 0% | Sem evidência facial, arquivo preservado |

O erro aumentou na traseira do gato em 18 pixels, na diagonal frontal esquerda da capivara em 12 e na mesma diagonal do pescador em 1. As outras 21 vistas dos personagens melhoraram. A silhueta não mede o relevo interno do rosto nem garante separação correta entre bigodes e bochechas.

## Protocolo

1. O ensaio reutiliza os GLBs texturizados da [projeção adaptativa](NITIDEZ-ADAPTATIVA.md) e verifica os oito recortes pelas assinaturas das observações. Na plataforma o mesmo ajuste ocorre após a pintura, antes da gravação do GLB.
2. A busca usa frente, traseira e perfis a 512 px. As propostas que aumentam o erro total das diagonais ou apenas empatam são descartadas. Um aumento individual de até três pixels é permitido nessa etapa. A orientação e a área das faces limitam as deformações.
3. A confirmação a 640 px exige redução do erro tanto nas vistas principais quanto nas diagonais. Em caso de reprovação, uma segunda busca a 384 px passa pelo mesmo controle. A avaliação a 800 px reabre os GLBs e usa as câmeras do controle. As resoluções mudam, mas as referências são as mesmas.
4. Foram verificados três níveis por modelo, com preservação de faces, coordenadas UV, textura e coincidência dos vértices das costuras. Os nove níveis dos personagens receberam ajustes. Os três do baú permaneceram intactos. Esta avaliação cobre arquivos estáticos e não valida animações ou colisores.

## Reprodução local

Com os arquivos de controle da projeção adaptativa em data/experiments/projection-v2 e as gerações em data/models, executar no ambiente Python do projeto.

```powershell
python scripts/study_part_geometry.py
python scripts/report_part_geometry.py
```

Os arquivos por modelo e os relatórios de validação ficam em data/experiments/parts-geometry-v1.
