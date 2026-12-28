# Regularidade dos pneus em movimento

O estúdio privado avalia os GLBs animados de veículos com quatro rodas reconhecidas. A medida é a diferença entre o maior e o menor raio de apoio ao longo de uma volta, em 720 direções perpendiculares ao eixo. As distâncias em milímetros correspondem aos modelos exportados com dimensão máxima de dois metros.

![Giro das rodas do gato e da viatura antes e depois](images/pneus-giro.gif)

A câmera ortográfica acompanha a roda isolada com enquadramento fixo antes e depois. A linha azul marca a tangência nominal. O GIF mostra 32 intervalos de uma volta no nível principal, com as transformações dos ossos lidas no Godot. A textura original permanece visível, incluindo falhas de preenchimento marrom.

| Veículo | Rodas ajustadas nos três níveis | Pior variação original | Pior variação final |
|---|---:|---:|---:|
| Gato | 11 de 12 | 8,84 mm | 5,59 mm |
| Capivara | 8 de 12 | 2,34 mm | 2,23 mm |
| Viatura | 11 de 12 | 6,07 mm | 3,40 mm |

Cada linha agrega três níveis e quatro rodas. A roda com maior variação pode mudar de um ensaio para outro. As medidas não avaliam suspensão ou dinâmica de contato em jogo.

## Método e limites

O procedimento calcula a distância de apoio ao redor do pivô. Suaviza a diferença para o raio máximo e desloca a região externa, limitada a 4,5% do raio por vértice. Uma compensação radial global restaura o volume. A coordenada ao longo do eixo da roda permanece fixa. São testadas quatro intensidades. A escolha requer redução superior a 2% na irregularidade, sem aumentar o raio máximo, o afastamento máximo do chão ou a oscilação em vista inclinada. Não há alteração em rodas quase circulares ou com variação superior a 12% do raio.

O processamento compara os dados binários dos arquivos antes e depois, excetuando as posições das rodas. As imagens, UVs, ossos, pivôs e posições da carroceria permanecem idênticos. A inspeção do repouso usa as oito vistas de cada nível, exigindo sobreposição de silhueta mínima de 0,999, erro médio de cor até 0,005 em escala unitária e erro relativo de volume até 0,00001. A interseção com a carroceria deve permanecer em até 0,1% do volume de cada roda em 24 posições. Se um nível falhar, o pacote original permanece.

Os nove clipes passaram pelas verificações de geometria, textura e interseção. O Godot 4.7.1 confirmou os pivôs, os movimentos esperados e o retorno ao repouso em 33 poses por clipe, inclusive a animação dos passageiros no gato e na capivara. Os modelos estáticos mantiveram as assinaturas originais. [Medições e assinaturas](experimentos/tire-v1.json).

## Reprodução

Os dados locais são os pacotes de `data/experiments/passenger-v1` e a cópia do veículo `cars__Cop` da validação. A execução usa a pasta separada `data/experiments/tire-packages`. Para repetir o processamento desde o início, usar uma pasta de saída nova.

```powershell
python scripts/check_tire.py
godot_console --headless --path data/experiments/beta-v1/godot --script (Resolve-Path scripts/check_package_motion.gd).Path -- (Resolve-Path data/experiments/tire-packages).Path cat capy car
python scripts/report_tire.py
```
