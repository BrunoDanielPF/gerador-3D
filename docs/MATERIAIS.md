# Segmentação de materiais e recuperação parcial do chapéu

![GLBs do pescador, antes e depois](images/materials/compare.png)

As três primeiras linhas mostram frente, diagonal e perfil no nível principal. A última mostra a diagonal do nível intermediário. As câmeras são compartilhadas por cada par. A faixa azul reaparece na frente e a aba perde a maior parte da segunda faixa lateral. Permanecem manchas na borda e mudanças abruptas de tonalidade na copa.

## Reconstrução

A opção **Refinar orelhas, cabelo e acessórios** compara as cores normalizadas das referências. Pelo menos seis vistas precisam concordar sobre duas cores contrastantes. A posição dos elementos da textura na superfície 3D permite ajustar um anel inclinado aos trechos visíveis da faixa. O ajuste exige suporte em pelo menos 13 de 16 setores.

A segmentação usa altura e raio relativos ao anel para separar copa, faixa e aba. Uma curva periódica estima o trajeto da faixa nas lacunas. Cada trecho recupera a mediana de oito amostras do mesmo material próximas em posição e orientação. A etapa final concilia as emendas da textura e rejeita aumento da média ou do percentil 95 nos pontos de validação.

A reconstrução geométrica examina 24 setores. Uma depressão curta entre dois arcos semelhantes pode receber um deslocamento radial limitado. A mudança precisa preservar a orientação local e aproximar o perfil da estimativa dos vizinhos. O algoritmo pressupõe uma aba regular e pode confundir uma dobra intencional com uma falha. A operação preserva faces e UVs e não cria peças completamente ausentes.

## Medições

Diferença média absoluta RGB nos cortes UV da região do chapéu, em escala de 0 a 255. A auditoria usa sete posições adicionais por aresta nos GLBs reabertos. Valores menores indicam mais continuidade, sem medir a exatidão da cor contra a imagem original.

| Nível do pescador | Anterior | Atual | Contorno da aba |
| --- | ---: | ---: | --- |
| Principal | 2,82 | 1,48 | Preservado |
| Intermediário | 3,20 | 2,55 | Um setor ajustado, deslocamento máximo de 0,74% da altura do modelo |
| Leve | 3,85 | 3,85 | Arquivo original preservado por falta de suporte para o anel |

A exportação integrada confirmou as decisões nos três níveis e a igualdade entre textura incorporada e PNG. Os nove arquivos do gato, da capivara e do baú conservaram seus hashes. Esses modelos são controles negativos. O pescador é o único exemplo real com chapéu contrastante neste conjunto. Os testes sintéticos incluem uma paleta verde e vermelha, um anel inclinado com arco oculto e uma depressão conhecida. A troca visual entre níveis ainda requer inspeção em movimento.

## Reprodução

O estudo parte dos produtos locais de [reconstrução regional](ORELHAS-ACESSORIOS.md). A preparação mantém a nova etapa desativada para gerar a base de comparação.

~~~powershell
.venv\Scripts\python.exe scripts/study_head_zones.py --observe
.venv\Scripts\python.exe scripts/study_materials.py
.venv\Scripts\python.exe scripts/verify_region_delivery.py --muzzle --parts --portrait --zones --materials
~~~

O arquivo data/experiments/materials-v1/report.json registra as decisões. O projeto game do mesmo diretório contém as 12 cenas verificadas no Godot 4.7.1 com check_component_scenes.gd.

![Cenas verificadas](images/materials/godot.jpg)
