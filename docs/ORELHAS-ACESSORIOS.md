# Forma e continuidade da pintura na parte superior da cabeça

![Recortes dos GLBs com a mesma câmera](images/head-zones/compare.png)

As porcentagens medem a redução da diferença de cor entre lados de uma emenda na região superior do modelo principal. O efeito visual é localizado. A faixa do chapéu ainda se projeta sobre a aba e há manchas próximas à base das orelhas.

## Forma por região

A observação multivista procura duas orelhas na frente com suporte dos perfis. Uma faixa escura sob um chapéu visto de costas fornece uma hipótese de cabelo. Sombras podem produzir o mesmo sinal. Acessórios superiores com fruta exigem pelo menos três detecções em vistas distintas. Essas regiões são aproximações e podem incluir parte da cabeça.

A avaliação compara larguras da silhueta em 68 alturas no topo do modelo com as máscaras das oito vistas. São avaliados deslocamentos suaves, ajustes por quartos de altura e uma combinação por programação linear. As diagonais participam da seleção. Para aceitar uma mudança, o erro médio regional precisa cair pelo menos 2% tanto nas vistas principais quanto nas diagonais. O erro médio do conjunto de alturas em cada vista deve permanecer dentro da tolerância numérica em relação à malha inicial. A verificação das normais limita distorções locais.

- Na capivara, ajustar a largura do quarto inferior da região das orelhas reduziu o erro médio diagonal de 2,389% para 2,298% da altura total no nível principal. Os dois níveis menores mantiveram a região original.
- O ajuste combinado do adorno foi aceito nos três níveis do gato e da capivara. No nível principal, o erro diagonal passou de 3,278% para 2,996% no gato e de 3,258% para 3,058% na capivara.
- As demais mudanças de forma foram descartadas. A forma do cabelo e do chapéu permanece original. O método desloca vértices existentes sem criar peças ausentes. A malha mestre permanece intacta.

## Continuidade da pintura

A correção aproxima a cor dos dois lados de cada corte UV com interpolação bilinear e deslocamento máximo de 12 unidades por canal RGB. A seleção usa os pontos de 25% e 75% da aresta. A medição abaixo reabre os GLBs e usa sete outras posições na mesma geometria, a 5%, 15%, 35%, 55%, 65%, 85% e 95%. Cada valor é a diferença absoluta média por canal entre lados do corte, de 0 a 255. Quanto menor, melhor.

| Modelo e nível | Original | Ajuste pelo centro | Nove amostras | Percentil 95 original → atual |
| --- | ---: | ---: | ---: | ---: |
| Pescador 0 | 5,067 | 4,894 | 2,655 | 18,12 → 10,95 |
| Pescador 1 | 4,861 | 4,662 | 3,157 | 17,97 → 12,10 |
| Pescador 2 | 5,026 | 4,974 | 4,057 | 14,56 → 13,67 |
| Gato 0 | 8,178 | 7,607 | 4,708 | 26,56 → 15,06 |
| Gato 1 | 9,675 | 9,675 | 6,297 | 26,80 → 19,16 |
| Gato 2 | 9,229 | 9,104 | 7,267 | 24,18 → 21,14 |
| Capivara 0 | 9,311 | 8,652 | 5,677 | 30,82 → 20,33 |
| Capivara 1 | 10,767 | 10,767 | 7,639 | 30,86 → 23,45 |
| Capivara 2 | 8,303 | 8,154 | 6,756 | 26,02 → 23,05 |

A média caiu em todas as regiões avaliadas. A métrica não distingue transições reais de material de erros de projeção. A fidelidade de estampas e o salto visual entre níveis ainda exigem avaliação própria.

## Controles e execução

Os três GLBs do baú conservaram seus hashes. O robô não ativou a detecção. O Godot 4.7.1 carregou as 12 cenas dos quatro modelos com os componentes previstos. O teste usa os arquivos locais dos estudos de retrato, partes faciais e pintura, identificados em `scripts/study_head_zones.py`. Os dados locais e pesos de inferência são necessários para repetir o estudo.

~~~powershell
.venv\Scripts\python.exe scripts/study_head_zones.py --observe
.venv\Scripts\python.exe scripts/report_head_zones.py
.venv\Scripts\python.exe scripts/verify_region_delivery.py --muzzle --parts --portrait --zones
~~~

O relatório numérico fica em data/experiments/head-zones-v1/report.json. A validação no motor usa check_component_scenes.gd e render_components.gd no projeto game desse diretório.

![Cenas no Godot](images/head-zones/godot.jpg)
