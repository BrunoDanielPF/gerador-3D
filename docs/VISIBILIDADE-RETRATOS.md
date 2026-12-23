# Visibilidade e retratos sem veículo

## Separação entre textura e renderização

![Mesmo GLB da capivara visualizado com o renderizador anterior e o atual](images/visibility/capy.png)

A cor na textura do focinho estava correta nos pontos amarelos investigados. A renderização interna mostrava fragmentos de triângulos posteriores. Descartar apenas as faces traseiras corrigiu parte das amostras e introduziu outras divergências. A solução usa uma passagem de profundidade seguida pela aplicação da cor na profundidade visível, com descarte de faces traseiras em volumes fechados de material unilateral. A verificação da malha ignora duplicações de vértices nas emendas UV. Malhas abertas e materiais de dupla face mantêm a renderização anterior.

O teste comparou a mesma malha texturizada com e sem a nova passagem. A vista frontal usa 1.024 px e as outras sete usam 512 px. Uma implementação independente na CPU calculou o triângulo visível e a cor por interpolação das coordenadas UV com correção de perspectiva. A seleção exige diferença superior a 0,10 em pelo menos um canal RGB normalizado e cobertura nas duas imagens.

| Modelo | Pixels verificados | Erro RGB médio anterior → atual, escala de 0 a 255 |
| --- | ---: | ---: |
| Capivara | 121 | 59,30 → 0,04 |
| Gato | 173 | 57,44 → 0,08 |
| Pescador | 318 | 52,47 → 0,02 |
| Baú | 41 | 33,71 → 0,01 |

As 653 amostras selecionadas se aproximaram da referência. Nenhuma silhueta mudou nas 32 vistas. O teste cobre o renderizador interno em malhas do nível 0. O arquivo GLB permaneceu igual nesse ensaio. Emendas reais da pintura e o comportamento de outros visualizadores exigem avaliação própria.

## Relevo do nariz do pescador

![Referência e renderizações do GLB anterior e atual com 12 mil triângulos](images/visibility/fisher.png)

A detecção exige cabeça e boca na frente, duas pupilas verticais alinhadas e cabeça confirmada nos dois perfis e nas duas diagonais frontais. A profundidade usa 17 seções entre olhos e boca. O indicador mede a distância média absoluta entre os perfis de relevo em relação à reta entre as extremidades da faixa. Os valores são expressos em pixels equivalentes da referência preparada, com altura útil de 339 px. A pintura frontal do nariz tem transição suave e preserva o entorno dos olhos.

Reduzir diretamente o mestre deformado mudou a triangulação e piorou algumas diagonais. O fluxo atual calibra as câmeras e reduz o volume original. A transferência do deslocamento usa cinco vizinhos do mestre após o mapeamento UV. Cada nível passa pela verificação de orientação das faces e pela comparação das quatro vistas antes de receber o ajuste. A transferência é desativada nos níveis com mapas de normais.

| Malha | Média dos dois perfis anterior → atual | Diagonais frontais |
| --- | ---: | --- |
| Mestre | 0,729 → 0,478 px | Iguais |
| 12.000 triângulos | 0,786 → 0,497 px | Iguais |
| 6.000 triângulos | 0,789 → 0,503 px | Iguais |
| 3.000 triângulos | 0,960 → 0,802 px | Iguais |

A redução de 34,39% no mestre corresponde a cerca de um quarto de pixel na faixa avaliada. As diagonais fazem parte da decisão. A comparação dos três pares de GLBs confirmou índices, coordenadas UV, posições X e Y iguais e ausência de alterações nos texels ocupados fora da caixa de controle do rosto. O teste usa os volumes densos já gerados, com o mesmo orçamento e referências. A barba, a lateral do chapéu e a região das orelhas ainda apresentam imperfeições.

O pescador é o primeiro exemplo positivo sem veículo. O robô e o baú foram recusados pelo reconhecimento e mantiveram as malhas originais. A validade para outros rostos ainda precisa ser medida. A integração com o Godot 4.7.1 foi exercitada nos três níveis do pescador, da capivara, do gato e do baú.

## Reprodução

Os estudos usam a base de dados local descrita em [regiões faciais](REGIOES-FACIAIS.md). Os pesos, referências brutas e pacotes completos ficam fora do Git. Os scripts de exportação exigem uma pasta de saída nova.

```powershell
./.venv/Scripts/python.exe scripts/verify_visibility.py
./.venv/Scripts/python.exe scripts/export_portrait.py
./.venv/Scripts/python.exe scripts/report_portrait.py
./.venv/Scripts/python.exe scripts/verify_region_delivery.py --muzzle --parts --portrait
```

Importar `data/experiments/visibility-v1/game` no Godot e executar a verificação e captura do [estudo regional](RECONSTRUCAO-REGIONAL.md). Finalizar com `scripts/report_region_shape.py --muzzle --parts --portrait`. Os testes sintéticos estão em `tests/test_portrait.py`.
