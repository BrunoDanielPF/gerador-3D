# Validação independente · conjunto v1

O [manifesto](beta-v1.json) fixa os arquivos de origem, as assinaturas das pranchas, a versão do código Python de geração e as opções por caso. O registro inicial antecede a primeira inferência e está no commit `10f965b`. A meta é aprovar pelo menos 85 casos no conjunto completo de 100. A coleção abaixo apresenta as **entradas** em vista oblíqua.

![Referências agrupadas em duas linhas por categoria](images/amostra-beta.png)

| Linhas | Categoria | Casos | Movimento solicitado |
|---|---|---:|---:|
| 1–2 | Humanos | 20 | 20 |
| 3–4 | Animais | 20 | 0 |
| 5–6 | Veículos | 20 | 8 |
| 7–8 | Objetos | 20 | 0 |
| 9–10 | Criaturas | 20 | 0 |

## Origem e alcance

As malhas de [Quaternius via CodePawl](https://huggingface.co/datasets/codepawl/quaternius-glb) e [Kay Lousberg](https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0/blob/main/addons/kaykit_character_pack_adventures/LICENSE.txt) têm indicação CC0. As fontes são fixadas por revisão e SHA-256. Os 100 arquivos e as 100 miniaturas normalizadas são distintos. A conferência local identificou 16 assinaturas de entradas anteriores e nenhuma coincidência exata. Há famílias com proporções e estilos semelhantes. A verificação não determina se algum exemplo integrou o treinamento dos modelos externos.

O Godot 4.7.1 produz oito vistas ortográficas por malha com elevação constante, luz relativa à câmera e material neutro para superfícies claras sem textura. Cada vista é centralizada e enquadrada de forma independente. O brilho é multiplicado por 0,85 antes da composição em fundo branco. A prancha de 2048 × 1216 px e o pedido de geração são os únicos arquivos de entrada entregues ao processo de reconstrução. A malha original fica separada. A amostra mede desempenho com vistas coerentes. Ilustrações com mudanças de pose, oclusões inconsistentes e estilos livres exigem validação própria.

## Protocolo

A execução alterna as cinco categorias. O motor Hunyuan3D-2mv Turbo recebe quatro vistas principais e o refinamento usa também as diagonais. O perfil de jogo solicita 12 mil triângulos no primeiro nível, três níveis com textura de 1024 px e escala de 2 m. A animação é exigida em humanos, automóveis, ônibus e ambulância. O perfil inclui opções experimentais de refinamento. As opções completas estão registradas por entrada.

O lote valida as assinaturas antes de iniciar, reserva uma pasta exclusiva por caso e ignora pastas já iniciadas. Uma interrupção deixa o caso pendente de auditoria. Falhas técnicas são mantidas no denominador. O processo para na primeira falha de infraestrutura para permitir diagnóstico. O arquivo `result.json` registra a etapa, o tempo e, quando disponíveis, o consumo de memória da GPU e a assinatura do GLB. O Godot verifica leitura, coordenadas UV e textura dos três níveis, além da presença de clipes quando exportados.

A comparação mostra o GLB principal sem luz adicional e a referência em cada ângulo, com enquadramento normalizado. Escala absoluta e movimento exigem inspeção adicional no Godot. Os [critérios visuais](PLANO-BETA.md#critérios-prévios-de-aceitação) são registrados como valores booleanos em `review.json`, por vista. Campo ausente, decisão incompleta ou assinatura divergente mantém o caso pendente. A ausência de uma animação exigida reprova o caso mesmo que o arquivo estático seja válido.

## Operação local

O diretório de trabalho é `data/experiments/beta-v1`. As pranchas originais ficam na máquina de validação. Para reproduzir as entradas a partir das malhas, executar `scripts/beta_sources.py` e chamar o Godot com um projeto vazio, o script `scripts/render_beta.gd` e o caminho absoluto do diretório de trabalho após `--`. A função `pack` de `scripts/beta_manifest.py` monta cada imagem em `sheets/<id>.png`. Diferenças de driver ou renderização podem alterar os pixels e impedir o uso do conjunto v1. O manifesto publicado permanece fixo.

Com os arquivos verificados e o ambiente Python do projeto ativo, os comandos abaixo processam até cinco casos ainda sem tentativa e consolidam as decisões disponíveis.

```powershell
python scripts/beta_run.py --limit 5
python scripts/beta_review.py
```

Para pausar entre gerações, criar o arquivo vazio `data/experiments/beta-v1/PAUSE`. Para retomar, retirar esse arquivo e executar o lote novamente. Os casos com pasta existente ficam preservados.

As comparações ficam em `jobs/<id>/comparison.png`. O resultado só confirma a meta após a conclusão dos 100 casos e a revisão visual. Ajustes baseados nessa amostra exigem um novo conjunto independente para confirmação.

## Primeira leitura do lote

As três primeiras exportações abriram no Godot 4.7.1 em três níveis. As três reprovaram no critério de pintura. A leitura parcial não estima a taxa de sucesso da coleção.

| Comparação das oito vistas | Tempo total | Constatação |
|---|---:|---|
| [Humano](images/beta-humano-01.png) | 227,8 s | Articulação rejeitada por falta de evidência. Faixas de cor nos ombros e pernas. |
| [Vaca](images/beta-vaca-01.png) | 210,6 s | Manchas marrons nas pernas e no ventre. Pintura do focinho deslocada. |
| [Carro](images/beta-carro-01.png) | 224,0 s | Quatro rodas com pivôs e repouso verificados em 33 poses por nível. Pintura incompleta no teto, faróis e pneus. |

[Reprodução do clipe exportado pelo carro em quatro ângulos](images/beta-carro.gif). O GIF usa 24 amostras do clipe principal renderizadas pelo Godot, com velocidade ajustada para inspeção.

## Preenchimento das regiões sem observação

O amostrador multivista inicia as regiões sem cor disponível com RGB (165, 107, 56) após conversão para 8 bits. O teste separado em `scripts/beta_paint_control.py` usa quatro controles anteriores. Em cada controle, oculta as faces de índice múltiplo de cinco e estima a cor a partir de faces próximas conectadas na superfície. A medida é o erro absoluto médio por canal de 0 a 255 somente onde a estimativa alcança a região ocultada. A última coluna mede o alcance nas lacunas reais, cuja cor correta não é conhecida.

| Controle | Cor fixa | Estimativa local | Pontos alcançados nas lacunas |
|---|---:|---:|---:|
| Pescador | 43,59 | 11,15 | 51.150 de 69.989 |
| Capivara | 52,42 | 21,82 | 29.031 de 116.128 |
| Gato | 65,84 | 25,42 | 37.247 de 124.023 |
| Baú | 22,89 | 6,41 | 58.736 de 201.073 |

Os pontos observados são preservados. A melhoria em faces ocultadas artificialmente ainda precisa ser confirmada em regiões extensas e transições entre materiais. O lote v1 conserva a geração original.
