# Forma Local · Preparação para o beta fechado

A meta cobre as fases 1 a 3. O serviço continua local. A abertura para usuários externos pertence à fase 4.

## 1. Consolidação da geração

- [x] Conferir a pintura nas oito vistas após ajustar a geometria por partes quando a projeção regional estiver ativa. Restaurar os vértices anteriores ao ajuste se a pintura ultrapassar os limites.
- [x] Integrar a reconstrução e articulação por componentes ao fluxo da interface, com validação do GLB em repouso e movimento. [Passageiro, rodas e controles](MONTAGEM-E-GESTOS.md#passageiro-e-rodas).
- [x] [Medir irregularidades](PNEUS.md) dos pneus no giro e testar correções sem alterar a pintura dos para-lamas.
- [x] Recalcular apenas as regiões com ajuste geométrico rejeitado pela pintura, com limite de tentativas e restauração do controle.
- [x] Corrigir diferenças de cor em emendas de baixo contraste fora da região facial, com proteção da pintura em oito vistas.
- [x] Separar lacunas confirmadas de bordas observadas dentro de um triângulo e conservar as possíveis estampas. [Medição em 27 texturas](PINTURA-LACUNAS.md).
- [ ] Distinguir estampas de projeções incorretas quando os dois lados da borda têm observações. Incluir fronteiras entre triângulos e medir contornos por região.
- [x] [Comparar a recuperação de lacunas por visibilidade](VALIDACAO-BETA.md#recuperação-de-cor-pela-superfície-visível) com a pintura anterior e o original em cinco categorias.
- [x] Avisar sobre [possível inversão do modelo](VALIDACAO-BETA.md#orientação-da-frente-e-da-traseira) no estúdio privado.
- [x] [Reavaliar a orientação antes da pintura do mestre e da criação dos eixos](VALIDACAO-BETA.md#orientação-do-mestre-e-eixos). Conferir o movimento após nova segmentação. O ensaio da ambulância reprovou em silhueta frontal e pintura traseira.
- [ ] Recuperar os detalhes frontais e traseiros após corrigir a orientação, com controle por câmera. Separar a roda inteira do para-lama e verificar o colisor em contato com o piso.
- [x] [Testar a articulação de uma mecha traseira junto à cabeça](VALIDACAO-BETA.md#cabelo-e-movimento-da-cabeça). Medir o contato com o tronco e a fidelidade em repouso nos três níveis.
- [x] [Medir os três níveis e o movimento das rodas](VALIDACAO-BETA.md#proporções-nos-três-níveis-e-movimento-das-rodas) em oito modelos e quatro animações.
- [x] Integrar a [comparação de proporções no estúdio](VALIDACAO-BETA.md#comparação-de-proporções-no-estúdio) com pacote separado, câmera por vista, controle de regressão por nível e inspeção de rodas.
- [ ] Validar o [ajuste de proporções antes da repintura](VALIDACAO-BETA.md#ajuste-das-proporções-antes-da-pintura) nos níveis reduzidos e nas peças móveis, com proteção de olhos, letras e rodas por vista.
- [ ] Validar em mais personagens com cabelo longo e acessórios antes de incorporar o recorte ao fluxo principal. Evitar transferência de cor entre roupa, pele e cabelo.
- [x] [Avaliar excedentes de volume por silhuetas opostas e diagonais](VALIDACAO-BETA.md#correção-experimental-de-volumes-e-projeção-ortográfica) e conferir a projeção ortográfica no Godot.
- [x] [Testar o preenchimento de aberturas entre peças finas](VALIDACAO-BETA.md#pintura-entre-peças-finas) e disponibilizar comparação opcional no estúdio privado com controle de cor por nível.
- [ ] Reduzir a perda de contornos nas aberturas. Preservar limites de material nas partes ocultas e exigir correspondência por região antes de escolher uma câmera para olhos e boca.
- [x] [Medir correspondências faciais em duas diagonais e conferir o GLB exportado](VALIDACAO-BETA.md#correspondências-faciais-e-profundidade). A verificação do experimento rejeita perdas locais mesmo com melhora média.
- [x] [Validar a profundidade por região com restrição de enquadramento após exportação](VALIDACAO-BETA.md#profundidade-local-com-textura-preservada). As duas variantes elegíveis são do mesmo personagem e continuam experimentais.
- [x] [Medir a correção de olhos pequenos em três vistas](VALIDACAO-BETA.md#marcas-duplicadas-nas-têmporas) com proteção das regiões originais. A correção permanece experimental.
- [x] [Medir a recuperação facial e o preenchimento conjunto](VALIDACAO-BETA.md#preenchimento-e-projeção-frontal) nos três níveis e destacar vistas com marcas desalinhadas no comparador de proporções.
- [x] [Medir o limite geométrico da pintura facial](VALIDACAO-BETA.md#limite-geométrico-da-pintura-facial) em 11 personagens, compartilhar a hipótese entre os três níveis e medir mudanças abaixo dos ombros.
- [x] [Comparar a projeção do corpo e a recuperação do rosto](VALIDACAO-BETA.md#projeção-do-corpo-e-recuperação-do-rosto) nas oito vistas de quatro personagens, com preservação de superfícies desconectadas.
- [x] [Separar falhas de posição e cor na região dos olhos](VALIDACAO-BETA.md#faixa-ocular-e-profundidade-dos-perfis) e medir as marcas por ângulo, mantendo a versão anterior quando houver regressões.
- [x] [Inspeção de olhos desenhados](VALIDACAO-BETA.md#inspeção-de-olhos-desenhados) em cinco vistas sem exigir ombros visíveis. Comparação privada dos recortes do original com a referência.
- [x] [Separar divergência entre as vistas e falta de encaixe na malha](VALIDACAO-BETA.md#posição-tridimensional-dos-olhos). Medir três estratégias de profundidade nos três níveis de detalhe.
- [x] [Recalibrar as câmeras pela silhueta](VALIDACAO-BETA.md#calibração-pela-silhueta) sem usar os olhos e comparar o efeito da repintura nas câmeras iniciais, intermediárias e ajustadas.
- [x] [Comparar aplicação única de cada olho](VALIDACAO-BETA.md#aplicação-única-dos-olhos) com e sem ajuste de profundidade. Bloquear regressões detectáveis de traços na pintura paralela.
- [x] [Medir o deslocamento do focinho e as depressões nas bochechas](VALIDACAO-BETA.md#controle-de-profundidade-do-focinho) com câmeras fixas. Calcular um limite de deslocamento comum aos três níveis e conferir os GLBs no Godot.
- [x] [Isolar dois pares de arcos na textura original](VALIDACAO-BETA.md#remoção-de-arcos-duplicados-na-textura-original), comparar as remoções no estúdio e conferir as variantes nos três níveis de detalhe no Godot.
- [x] [Medir a exposição de um traço por olho](VALIDACAO-BETA.md#visibilidade-dos-olhos-reposicionados) em oito ângulos e oferecer um GLB separado para inspeção no estúdio privado.
- [x] [Medir o desvio dos centros dos olhos em cinco ângulos](VALIDACAO-BETA.md#posição-dos-olhos-e-volume-facial) no painel e comparar profundidade isolada e ajuste conjunto no Godot.
- [x] [Avaliar a repintura após ajuste de volume e oferecer uma alternativa localizada para a testa](VALIDACAO-BETA.md#continuidade-da-pintura-na-testa) com proteção dos olhos e verificação das estampas.
- [x] [Proteger a boca, o focinho e os traços escuros das bochechas](VALIDACAO-BETA.md#proteção-do-focinho-e-das-bochechas) em personagens com olhos em arco e correspondência frontal.
- [ ] Reconstruir bigodes ausentes e distinguir cópias em profundidades diferentes. Conferir o contorno junto à fruta e as faixas de cor acima do focinho.
- [x] [Comparar transferência direta e registro bidirecional](VALIDACAO-BETA.md#registro-local-entre-projeção-e-referência) nas cinco categorias, reservando as diagonais para conferir a correção adicional.
- [x] [Medir resíduos da cor de reserva](VALIDACAO-BETA.md#origem-da-cor-de-reserva) na superfície e nas margens de oito modelos. Registrar a origem antes da projeção nas novas exportações.
- [x] [Conferir a recuperação de lacunas em perspectiva e em projeção ortográfica](VALIDACAO-BETA.md#concordância-entre-câmeras), protegendo pontos compartilhados na revisão local.
- [x] [Comparar limites globais, correspondências entre câmeras e propagação por superfície](VALIDACAO-BETA.md#cores-por-região-e-origem-da-pintura). Conferir separadamente os mapas da cabeça e das rodas.
- [ ] Distinguir materiais de estampas no interior de uma mesma peça. Verificar as transições entre vidro, teto e capô, preservar faixas e faróis e testar o preenchimento de regiões ocultas da cabeça sem recuperar a cor de reserva.
- [ ] Medir o deslocamento dos olhos em relação às bochechas, focinho e orelhas em cada perfil. Verificar quando o olho aparece na referência traseira oblíqua antes de penalizar a exposição. Manter a pintura original como padrão.
- [ ] Distinguir têmporas, sobrancelhas e acessórios antes de ajustar a profundidade. Confirmar um ponto de superfície por olho nas vistas em que ele é visível antes de eliminar marcas. Verificar resíduos nas armas e roupas à altura dos ombros.
- [ ] Preservar contornos e olhos durante a remoção das marcas. Conferir a convexidade de perfil, a consistência visual entre níveis de detalhe e focinhos sem par frontal confirmado.
- [x] [Alertar sobre possível lateral na posição frontal](VALIDACAO-BETA.md#orientação-dos-recortes-de-veículos) antes da reconstrução e da escolha de eixos. O lote original permanece como controle.
- [x] [Testar a pintura independente da banda de rodagem](VALIDACAO-BETA.md#banda-de-rodagem-e-malha-fixa) com proteção do cubo e das estampas, inclusive nos pneus dianteiros do táxi com oscilação elevada.
- [x] [Verificar a pintura paralela nos pacotes animados](VALIDACAO-BETA.md#pintura-paralela-em-movimento) e apresentar o motivo da rejeição no estúdio.
- [x] [Isolar o efeito da largura, das faces internas e dos fragmentos fixos](VALIDACAO-BETA.md#largura-e-pintura-interna-dos-pneus) nos quatro veículos de controle.
- [ ] Corrigir a parte fixa que aparece sob o veículo atrás dos pneus. Comparar a profundidade do corte com a largura observada nas vistas frontal e traseira e verificar a folga no giro antes de integrar a nova pintura.
- [x] Comparar a qualidade do mestre, dos níveis exportados e da pintura no pacote final. Cobrir os casos com e sem rosto e testar regressões no Godot. [Resultados e reprodução](QUALIDADE-PACOTE.md).
- [x] Conferir a orientação e o enquadramento das vistas oblíquas antes de ajustar a forma do mestre. [Comparação com a geometria fixa](QUALIDADE-PACOTE.md#orientação-e-enquadramento).

### Evidência do controle conjunto de forma e pintura

O comando `.venv\Scripts\python.exe scripts/check_paint_guard.py` usa as referências locais do estudo de projeção adaptativa e os três níveis já texturizados de cada modelo. A conferência valida os arquivos de referência, aplica a mesma rotina da exportação e compara as coordenadas UV e os pixels da textura. Os arquivos de origem permanecem intactos.

| Controle | Principal | LOD 1 | LOD 2 |
|---|---|---|---|
| Gato | Recuperado | Aceito | Aceito |
| Capivara | Aceito | Aceito | Recuperado |
| Pescador | Revertido | Recuperado | Recuperado |
| Baú | Sem proposta | Sem proposta | Sem proposta |

A recuperação recomeça sempre com os vértices originais. Quando há mais de uma peça, testa a de maior ganho isoladamente e depois o restante do conjunto. Outras três alternativas reduzem o deslocamento a 1/2, 1/4 e 1/8. A primeira proposta que melhora a silhueta nas vistas principais e diagonais nas duas resoluções e respeita os limites da pintura encerra a busca. O histórico de decisões fica em `part_geometry.retries`. A ausência de evidência suficiente mantém a peça inalterada.

| Ajuste recuperado | Tentativas adicionais | Redução do erro de silhueta nas oito vistas a 640 px |
|---|---:|---:|
| Gato principal · bigode | 1 | 54 pixels |
| Capivara LOD 2 · focinho | 1 | 168 pixels |
| Pescador LOD 1 · orelha | 2 | 5 pixels |
| Pescador LOD 2 · chapéu | 3 | 59 pixels |

As medidas representam a soma das diferenças entre máscaras antes e depois do ajuste. Ganhos pequenos podem ser imperceptíveis. Os 12 GLBs estáticos foram reabertos para verificar faces, vértices, UVs e textura. O Godot 4.7.1 confirmou a presença de malha, coordenadas UV e textura nos 12 arquivos. Para repetir a importação após o teste Python, executar no PowerShell com o projeto local de validação disponível.

```powershell
godot_console --headless --path data/experiments/parts-finish-v1 --script (Resolve-Path scripts/check_paint_guard.gd).Path -- (Resolve-Path data/experiments/paint-guard).Path
```

O controle mede o aumento do erro absoluto de cor, da fração de contornos desalinhados e do desvio do contraste relativo ao ideal 1. Os limites experimentais por vista são 0,05, 0,006 e 0,01. Na média das oito vistas são 0,01, 0,001 e 0,002. Com nitidez adaptativa, o aumento de erro de cor e gradiente em regiões faciais válidas fica limitado a 0,25 e 0,35. O relatório fica em `lods[].part_geometry.paint_guard` nos metadados. Esses controles são de desenvolvimento e ficam fora da amostra inédita.

## 2. Validação independente

- [x] [Conjunto v1](VALIDACAO-BETA.md). Fixar antes da execução um conjunto de 100 pranchas inéditas autorizadas. Reservar 20 para cada categoria de humanos, animais, veículos, objetos e criaturas. Registrar origem, licença, identificador e assinatura de cada arquivo. Excluir variações do mesmo desenho e materiais usados no desenvolvimento.
- [x] Congelar versão e parâmetros. Registrar falhas de geração no denominador e separar resultados por categoria. Impedir a escolha manual da melhor tentativa.
- [x] [Rodada v1 concluída](VALIDACAO-BETA.md#resultado-final-da-primeira-rodada). Avaliar cada saída nas oito vistas, registrando aprovação ou reprovação para cada critério abaixo. Conservar as evidências e verificar a abertura do GLB no Godot.
- [ ] Alcançar pelo menos 85 aprovações em 100. Após ajustes orientados pelos resultados, classificar o conjunto como controle de desenvolvimento e usar outra amostra inédita para confirmar generalização.

### Critérios prévios de aceitação

Cada caso precisa passar em todos os critérios aplicáveis. Uma avaliação incompleta permanece pendente e não soma aprovação.

1. GLB carregável, com textura, escala e orientação corretas.
2. Silhueta e proporções reconhecíveis, sem cortes, buracos ou deformações que descaracterizem a referência.
3. Pintura legível, sem duplicação facial ou transferência visível entre peças.
4. Elementos distintivos presentes e posicionados nas vistas correspondentes.
5. Quando o perfil solicitar movimento, articulação coerente e retorno ao repouso sem desprender peças.

## 3. Preparação da plataforma

[Modo de testes privado, dados e limites](ESTUDIO-PRIVADO.md)

- [x] Autenticação e isolamento de projetos, histórico, originais, diagnósticos e downloads. Testar com duas contas e acesso anônimo.
- [x] Fila com limites por usuário, exclusão mútua da GPU, cancelamento e recuperação após reinício.
- [x] Monitoramento de falhas, duração e recursos sem registrar imagens ou credenciais.
- [x] [Inventário de código e pesos e pendências de distribuição](../THIRD_PARTY_NOTICES.md), [privacidade, retenção e exclusão de dados](ESTUDIO-PRIVADO.md#dados-e-retenção). O levantamento não autoriza a distribuição.
- [ ] Conferir mídias públicas, direitos de uso e termos dos binários e pesos pendentes antes da distribuição.
- [x] [Instalação simplificada](ESTUDIO-PRIVADO.md#instalação-e-acesso), diagnóstico de requisitos e teste em ambiente limpo.
