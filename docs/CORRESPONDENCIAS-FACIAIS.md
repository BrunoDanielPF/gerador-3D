# Olhos, focinho e evidência entre modelos

Rodada de 11/12/2026. Implementadas associações faciais sobre a superfície, validação em outra vista e um ensaio de limpeza que usa somente cores observadas concordantes. Também foram executadas duas consultas neurais locais em recortes ampliados. **A duplicação ainda não foi corrigida com segurança e nenhum modelo principal foi alterado.**

## Correspondência antes da pintura

Para cada lado, a associação usa marcas da frente e da lateral. O algoritmo considera as combinações de candidatos, procura um ponto conjuntamente visível na superfície e exige erro de treinamento de até 4 pixels, além de uma margem de 2 pixels entre associações concorrentes. Só depois projeta o ponto no três quartos reservado e confere posição, unicidade e visibilidade, com limite de 6 pixels. As marcas reservadas não escolhem o par de treinamento.

As câmeras permanecem fixas durante a associação. As câmeras oblíquas são previamente calibradas sobre a silhueta completa da malha de controle; portanto a reserva é do ajuste local de pontos, não de toda a preparação da referência. São ensaios com casos conhecidos, sem alegação de teste cego.

Na capivara, nenhuma associação sobre a superfície passou. Dois pares ilustram a diferença entre permitir um ponto livre no espaço e exigir que ele exista na superfície visível:

| Par de observações | Maior erro do ponto livre | Maior erro do ponto na superfície |
| --- | --- | --- |
| Frente/lateral esquerda, candidatos 1/0 | 3,62 px | 35,78 px |
| Frente/lateral direita, candidatos 0/1 | 3,49 px | 10,90 px |

Isso localiza uma incompatibilidade entre marcas, câmeras e superfície. **Não prova que a malha seja a única causa**, nem que esses pares sejam os olhos corretos: a identidade ainda precisa ser confirmada. O ponto livre não autoriza mover a cabeça ou apagar sua pintura. Os detalhes completos, inclusive tentativas recusadas, são registrados no relatório.

O focinho é tratado como região protegida. O centro de uma caixa de focinho muda com a perspectiva e não equivale a uma ponta anatômica fixa; não foi usado como controle de deformação. Quando falta uma caixa lateral, a metade inferior da máscara da cabeça fica protegida por uma hipótese conservadora explícita.

## Outros modelos e detector neural

| Caso | Resultado |
| --- | --- |
| Capivara | Marcas de olhos fechados admitidas; associações de superfície recusadas |
| Gato | Cabeça confundida com o conjunto/veículo e máscara ausente; sem pintura automática |
| Pescador | Diagnóstico executado; marcas escuras incluem barba/sobrancelhas e não passam no contrato de olhos fechados |
| Baú | Controle sem evidência de cabeça; nenhuma correção facial |

Para sair da dependência exclusiva de componentes escuros, GroundingDINO local, já instalado e com revisão fixada, foi aplicado a recortes ampliados. Foram comparadas consultas por olhos/nariz/boca e por olhos/sobrancelhas/nariz/boca. Cada consulta executou oito inferências: três vistas da capivara, duas do gato e três do pescador. O terceiro recorte do gato se absteve por falta de hipótese localizada única.

As caixas abaixo são **hipóteses reais do detector sobre as referências**, incluindo erros. Não são alterações de um modelo 3D.

![Pescador: detector confunde sobrancelhas e olhos](images/facial-tracks/fisher-detector.webp)

![Capivara: caixas faciais e hipóteses grandes ou sobrepostas](images/facial-tracks/capy-detector.webp)

O detector encontra vários elementos, mas retorna duplicatas, caixas que cobrem quase todo o rosto e rótulos mistos. No pescador frontal, sobrancelhas foram marcadas como olhos, enquanto alguns olhos reais não foram localizados. Acrescentar “sobrancelha” ao texto não resolveu isso consistentemente; olhos fechados também receberam esse rótulo. Nenhuma dessas caixas foi promovida a ponto facial confiável ou usada para remover pintura.

O recorte alternativo do gato usa uma hipótese de cabeça de menor confiança apenas para inspeção; isso não modifica o limite do pipeline nem confirma sua identidade. Os tempos registrados das consultas foram aproximadamente 6,3 s e 4,8 s após carregar o modelo. Não incluem carregamento dos pesos ou toda a preparação anterior; não foi medido pico novo de VRAM.

## Ensaio independente de cores observadas

Como as associações falharam, o modo padrão recusa limpeza. Um segundo ensaio, explicitamente habilitado e isolado, investigou se a duplicação poderia ser removida apenas por consenso fotométrico, sem deslocar/adicionar olhos ou supor um ponto 3D validado.

A substituição exige que o texel atual seja escuro e corresponda a uma marca suspeita no render. Pelo menos duas fontes cardinais precisam observar cores claras concordantes; qualquer observação visível não clara impede remoção. Uma projeção em olho esperado ou focinho também impede a troca. As cores vêm de uma fonte realmente observada, sem estimar pelagem por vizinhança. Partes explícitas e tudo fora da região da cabeça ficam preservados.

Na capivara foram examinados **57.932 texels elegíveis**, dos quais **1.092** passaram pelo filtro inicial de suspeita. Nenhum reuniu o suporte completo: **zero texels alterados**. Gato, pescador e baú se abstiveram pelas condições acima. Nenhum ganho visual é atribuído a esse ensaio, e uma falha de correspondência não pode ser contornada para promover automaticamente pintura.

## O que falta

O próximo passo é obter identidade e pontos faciais melhores, com confirmação de olho versus sobrancelha e um ponto anatômico de nariz, antes de usá-los como controles. Essa evidência deverá ser testada em personagens com olhos fechados, olhos abertos e barba, incluindo um caso novo fora da escolha dos parâmetros. Depois será possível comparar ajustes limitados de forma/câmera com repintura localizada em vistas reservadas. Aumentar tolerâncias ou apagar marcas somente pela contagem não resolve a causa medida.

## Reprodução e validação

```powershell
./.venv/Scripts/python.exe scripts/experiment_facial_tracks.py --output data/experiments/NOVAS-CORRESPONDENCIAS
./.venv/Scripts/python.exe scripts/experiment_facial_tracks.py --output data/experiments/NOVO-CONSENSO --allow-unanchored-color-trial
./.venv/Scripts/python.exe scripts/detect_facial_marks.py --output data/experiments/NOVAS-MARCAS
./.venv/Scripts/python.exe scripts/detect_facial_marks.py --output data/experiments/NOVAS-MARCAS-SOBRANCELHAS --prompt 'an eye. an eyebrow. a nose. a mouth.'
```

Exigem os controles e máscaras locais. Os ensaios serializam o acesso à GPU e verificam que os GLBs de origem permanecem iguais por SHA256. O avaliador de pintura distingue o rótulo de consenso facial de pintura neural. Os novos testes cobrem independência das marcas reservadas, ambiguidade, oclusão, coordenadas inválidas, proteção do olho/focinho, suporte insuficiente e cores contraditórias. A galeria do README também verifica o modelo de origem e diferencia abstenção de tentativa executada.

[Relatórios compactados](experimentos/facial-tracks-2026-12-11.json); procedência em `images/facial-tracks/sources.json`. Artefatos completos em `data/experiments/facial-tracks-v1`, `v2`, `v3`, `facial-neural-v1` e `v2`, fora do Git.

Validação final desta rodada: **228 testes Python passaram**. Interface JavaScript sem alterações; a última execução dos 30 testes permanece a da rodada anterior.
