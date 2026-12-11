# Forma Local · gerador 3D

Transforme imagens de referência em modelos 3D estáticos, revise o resultado no navegador e exporte GLB para Godot 4. A reconstrução usa a GPU NVIDIA do próprio computador, com inferência local e sem chave de API.

**Estado: protótipo experimental em desenvolvimento.** A fidelidade de forma, profundidade e pintura ainda está sendo refinada. Os modelos exigem revisão antes de entrar em um jogo.

O [plano de evolução da reconstrução e da pintura](docs/PLANO-EVOLUCAO-RECONSTRUCAO.md) organiza as próximas explorações: comparação de motores, ajuste conjunto de forma/câmeras, aparência no mestre e revisão assistida, com métricas, controles e critérios de adoção. As estratégias estão planejadas; ainda não representam ganhos implementados.

## Como uma referência vira um modelo

O exemplo principal desta sequência é o **pescador**, com oito vistas. As imagens abaixo são recortes de entradas, diagnósticos e renderizações reais do protótipo. Não representam resultados ideais: preservam as limitações observadas durante os testes.

### 1. Separar e conferir as vistas

A prancha é dividida em oito imagens, com remoção de fundo e conferência da ordem. No fluxo atual, quatro vistas cardinais condicionam a geometria; as demais também ajudam nos diagnósticos e refinamentos.

![Oito vistas recortadas e preparadas](docs/images/pipeline/01-referencias.webp)

### 2. Inspecionar bordas e contornos

O limite do objeto e as bordas da imagem são destacados para inspeção. Esse mapa auxiliar não é um condicionamento neural extra nem uma garantia de reconstrução correta.

![Contornos e bordas observados nas referências](docs/images/pipeline/02-bordas.webp)

### 3. Observar as cores da referência

A paleta mostra cores medidas dos pixels do objeto. A pintura posterior ainda precisa respeitar a identidade das peças e a visibilidade entre vistas.

![Paletas medidas e referências correspondentes](docs/images/pipeline/03-paleta.webp)

### 4. Reconstruir e conferir o volume sem pintura

A superfície estimada pode ser explorada em 3D antes da textura. Isso ajuda a distinguir defeitos de forma de problemas introduzidos na pintura.

![Volume real reconstruído, com material cinza](docs/images/pipeline/04-volume.webp)

### 5. Visualizar a profundidade relativa

O mapa representa a profundidade da superfície reconstruída em relação à câmera. Não mede distâncias físicas reais a partir do desenho.

![Profundidade relativa calculada da malha](docs/images/pipeline/05-profundidade.webp)

### 6. Identificar regiões e conferir alinhamentos

Modelos locais propõem partes e máscaras. As regiões destacadas são hipóteses; podem confundir acessórios, outras faces ou o próprio veículo e precisam passar por verificações.

![Hipóteses de regiões da cabeça nas referências](docs/images/pipeline/06-regioes.webp)

### 7. Aplicar a pintura na superfície

As imagens são projetadas nas partes visíveis e exportadas como textura UV. Abaixo está a mesma malha cinza e pintada; as emendas ainda visíveis fazem parte do resultado real em desenvolvimento.

![Mesma geometria sem pintura e com textura UV](docs/images/pipeline/07-pintura.webp)

### 8. Avaliar, tentar corrigir e comparar novamente

O ciclo experimental da cabeça separa mestre cinza, LOD cinza e pintura. Testa correções locais e recusa tentativas que piorem outras vistas ou apaguem marcas legítimas. No pescador, o ciclo se absteve de corrigir automaticamente o rosto: barba e olhos abertos estão fora do contrato conservador de olhos fechados. A última coluna mostra o controle mantido, sem fingir uma tentativa de correção.

![Pescador: referência, volumes cinza, pintura atual e controle mantido](docs/images/pipeline/08-avaliacao.webp)

Depois da revisão, o pacote disponibiliza GLBs, três níveis de detalhe, materiais e colisão para Godot. A animação permanece uma etapa futura. As imagens foram preparadas por [um script reproduzível](scripts/build_readme_images.py), com [fontes e hashes dos artefatos locais](docs/images/pipeline/sources.json).

## Onde estamos perdendo qualidade — medição E00

Comparamos mestre denso, três LODs e pintura em **pescador, gato, capivara e baú**, nas oito vistas. Os controles originais foram preservados; esta rodada mede as perdas e não aplica uma nova correção.

| Caso | Erro de contorno: mestre → LOD 0 | Erro RGB: LOD 0 → LOD 2 |
| --- | ---: | ---: |
| Pescador | 3,833 → 3,834 px | 0,06255 → 0,06511 |
| Gato | 4,028 → 4,028 px | 0,11543 → 0,12496 |
| Capivara | 4,399 → 4,214 px | 0,09888 → 0,10548 |
| Baú | 3,302 → 3,299 px | 0,05045 → 0,05152 |

O desacordo com a referência já aparece no mestre. O LOD 0 preserva quase todo o contorno global; há perda de relevo, cuja aparência os mapas de normais ajudam a recuperar. Gato e capivara também passam por reconstrução de rodas, separada nos controles adicionais. A pintura tem maior erro nas oblíquas e piora na média dos LODs menores. RGB não é uma nota de nitidez nem prova que um olho esteja correto; cobertura e limitações estão no relatório.

Referência → mestre cinza → LOD 0 cinza → LOD 0 com cor, sem luz adicional:

![Comparação real das etapas no pescador](docs/images/stage-quality/fisher-overview.webp)

Veja [as medições, câmeras, controles e decisões](docs/AUDITORIA-MESTRE-LOD-PINTURA.md), a [comparação dos quatro modelos](docs/images/stage-quality/all-models.webp) e os detalhes do [gato](docs/images/stage-quality/cat-overview.webp), da [capivara](docs/images/stage-quality/capy-overview.webp) e do [baú](docs/images/stage-quality/chest-overview.webp). **246 testes Python e 30 JavaScript passaram.** A duplicação facial permanece pendente. A auditoria também identificou contatos não manifold nos dois LODs menores do gato, registrados para correção; os próximos experimentos serão orientados por estas medidas.

## Evolução recente: preservar componentes da cabeça

O experimento agora diferencia o núcleo facial de uma cabeça com orelhas, chapéu e fruta, e exige evidência desses componentes na avaliação regional. Foram testados pescador, gato, capivara e baú, com três novas inferências locais. O baú permaneceu sem hipótese facial aceita.

![Pescador: referência, mestre cinza, regional anterior e nova candidata](docs/images/head-bundles/fisher-mobile.webp)

Na capivara, a nova entrada recuperou orelhas e fruta que a regional anterior omitia. O focinho e a estabilidade entre vistas continuam insuficientes. **Nenhuma candidata substituiu o mestre; esta rodada não modifica a pintura.** O próximo passo é validar correspondências internas antes de ajustar a forma e retomar a pintura oblíqua. [Comparações dos quatro casos, medidas e próximos critérios](docs/REGIOES-E-COMPONENTES.md). **271 testes Python e 30 JavaScript passaram.**

## O que já funciona

- Importação de PNG, JPG e WebP, com remoção local de fundo.
- Reconstrução de uma imagem com TripoSR ou Hunyuan 2mini experimental.
- Prancha multivista 4 × 2 com conferência manual da ordem das oito vistas.
- Prévia 3D com órbita, zoom, malha e comparação entre referência e resultado.
- Comparação do volume original, antes dos refinamentos e da redução.
- Etapas reais de processamento, contornos, profundidade estimada, histórico e diagnósticos.
- Texturas UV, três níveis de detalhe e colisão convexa separada.
- Exportação em GLB com Y para cima, escala em metros e base no chão.
- Refinamentos experimentais de rosto e rodas, com rejeição de hipóteses incompatíveis.

## Requisitos

Ambiente verificado: **Windows, Python 3.12.8, GPU NVIDIA RTX 3050 Laptop com 6 GB de VRAM, 64 GB de RAM e Node.js 22**. Essa configuração descreve os testes locais, não um requisito mínimo garantido.

Instale Python 3.12, Git e os drivers NVIDIA. Node.js é necessário para os testes JavaScript e a manutenção das dependências do visualizador. A inferência usa PyTorch 2.8 com CUDA 12.6; a instalação fixa está em `requirements-lock.txt`. Outras plataformas ainda não foram validadas.

Reserve espaço para o ambiente Python e os pesos dos motores. Cada variante multivista Hunyuan baixa aproximadamente 4,93 GB de pesos, além dos componentes auxiliares. É necessária internet na instalação e no primeiro uso de cada componente.

## Instalação e execução

```powershell
git clone https://github.com/BrunoDanielPF/gerador-3D.git
cd gerador-3D
./instalar.ps1
./iniciar.ps1
```

Abra **http://127.0.0.1:8765**. O servidor permanece em localhost; não é um serviço público com autenticação e isolamento entre usuários.

O instalador cria `.venv`, instala as dependências e obtém o código oficial TripoSR no commit fixado. Não altera o Python global. Os módulos Three.js e sua licença já estão em `web/vendor/three/`; não dependem de CDN.

Para habilitar os motores Hunyuan experimentais:

```powershell
./instalar-experimento-hunyuan.ps1
./iniciar.ps1
```

O instalador opcional obtém o código Hunyuan fixado e prepara as dependências adicionais. Os pesos são baixados no primeiro uso e ficam no cache local. As imagens de referência são processadas localmente, sem envio para uma API de geração.

Depois de preparar todos os caches necessários, é possível iniciar em modo offline:

```powershell
$env:HF_HUB_OFFLINE = '1'
./iniciar.ps1
```

O modo offline não substitui a preparação prévia dos pesos e configurações de cada motor.

## Como gerar

1. Importe uma referência com o objeto completo e fundo simples.
2. Escolha o motor e confira a ordem das vistas, se usar uma prancha.
3. Defina nome, dimensão em metros, resolução e orçamento de triângulos.
4. Gere e acompanhe as etapas reais do processamento.
5. Revise todos os lados. Use **Comparar referência e 3D** e **Volume original · antes da redução** para inspecionar perdas de forma.
6. Baixe o pacote e configure os modelos na sua cena Godot.

Os perfis iniciais sugerem 1.500 triângulos para mobile, 3.000 para navegador e 8.000 para desktop. São orçamentos editáveis de exportação, não garantias de desempenho ou limites do modelo neural. A reconstrução detalhada é preservada separadamente.

### Preparar uma prancha multivista

Use uma grade de quatro colunas e duas linhas, mantendo o mesmo objeto, pose, peças, proporções e iluminação:

| Linha | Coluna 1 | Coluna 2 | Coluna 3 | Coluna 4 |
| --- | --- | --- | --- | --- |
| Superior | Frente | Frente 3/4 esquerda | Lateral esquerda | Traseira 3/4 esquerda |
| Inferior | Traseira | Traseira 3/4 direita | Lateral direita | Frente 3/4 direita |

Reserve os 16% inferiores de cada célula para legenda ou margem. Confira e, se necessário, corrija os rótulos dos recortes na interface antes de confirmar a ordem.

No fluxo padrão multivista, **frente, traseira e laterais** condicionam a geometria e a textura. As quatro vistas intermediárias ajudam na inspeção e em experimentos; a prancha de oito células não significa que oito imagens sejam fornecidas diretamente ao motor neural.

Prefira vistas maiores e coerentes. Mais ângulos não corrigem desenhos contraditórios automaticamente.

## Arquivos exportados

| Arquivo | Conteúdo |
| --- | --- |
| `model.glb` | Modelo principal com textura UV ou cores nos vértices |
| `model-lod1.glb`, `model-lod2.glb` | Versões com orçamentos menores |
| `model-high.glb` | Volume reconstruído antes dos refinamentos e da redução |
| `collision.glb` | Colisão convexa aproximada, separada |
| `model-texture.png` e variantes | Texturas dos níveis de detalhe |
| `model-normal.png` e variantes | Mapas de normais opcionais, também incorporados no GLB |
| `reference*.png` | Referências utilizadas na reconstrução |
| `metadata.json`, `quality-report.json` | Parâmetros, medidas reais e diagnósticos disponíveis |
| `process.json`, `process/`, `diagnostics/` | Histórico e artefatos das etapas disponíveis |
| `GODOT.md`, `godot-asset.zip` | Instruções e pacote para importação |

Copie os GLBs para o projeto Godot e arraste o modelo para uma cena 3D. Os LODs não fazem troca automática, e a colisão precisa ser vinculada ao corpo físico. Confira a direção frontal, a escala e o encaixe da colisão. Materiais com cores nos vértices precisam usá-las como albedo.

## Qualidade e limitações atuais

A reconstrução é uma estimativa. Peças pequenas podem desaparecer ou se fundir; regiões ocultas, proporções e posições podem divergir. A pintura ainda pode apresentar emendas, projeções duplicadas e vazamento de cor entre elementos. A iluminação presente na referência pode ficar gravada na textura; não há separação física completa de materiais.

Os resultados são **estáticos, sem rig ou animações**. Rodas regularizadas continuam consolidadas na malha. Animação de rodas, personagens e acessórios é uma etapa futura.

Aumentar a densidade da malha não garante fidelidade. No controle do gato, passar da extração Turbo 256 para 384 aumentou de cerca de 490 mil para 1,10 milhão de faces com pouca mudança visual. Um ensaio separado com **Hunyuan multivista Standard, outros pesos e 30 passos** melhorou alguns detalhes, mas manteve defeitos de traseira e proporção. Esse perfil permanece experimental e não está selecionável na interface padrão.

A opção experimental **Preservar relevo nos LODs** transfere normais do mestre para os modelos leves e inclui os mapas no GLB. Ela exige faces suaves e não recupera silhuetas ou peças ausentes. Pescador e capivara foram importados no Godot com os três LODs e seus mapas. Ainda não há medição de desempenho em celulares físicos nem alegação de qualidade equivalente a serviços comerciais.

A opção **Proteger pintura das rodas** exige correção das rodas e restringe as fontes por instância e por região de pneu/cubo. O estepe ainda não está coberto; áreas sem fonte válida usam cores estimadas. Veja [relevo e pintura por peça](docs/PRESERVACAO-RELEVO.md).

A opção experimental **Preservar acessórios finos** usa espessura estimada para orientar a redução dos LODs. Melhorou a preservação da vara do pescador; os pesos não superaram a redução sem pesos no baú. Permanece desativada por padrão. Veja [comparações isoladas e limites](docs/ACESSORIOS-FINOS.md) e [o controle independente do baú](docs/TESTE-GENERALIZACAO-BAU.md).

A opção **Verificar oclusão por raios** impede que projeções ocultas atravessem superfícies próximas. É experimental e pode aumentar as regiões com cor estimada. Foi comparada no baú, pescador e capivara; o ganho visual foi discreto. Veja [resultados e o ensaio de câmeras recusado](docs/OCLUSAO-E-CALIBRACAO.md).

**Completar pequenas falhas de cor** estima cores em lacunas locais com vizinhos concordantes, preservando regiões observadas e protegidas do rosto/rodas. Exige verificação por raios e fica desativada por padrão. O alinhamento por traços nas imagens originais foi testado nos três casos e recusado por falta de ganho consistente. Veja [comparações, limites e integração](docs/CORRESPONDENCIAS-E-LACUNAS.md).

A repetição com o pescador confirmou ganhos locais de definição e regressões de contorno no Standard. A troca de perfil não foi promovida ao padrão. Veja [a comparação com controles de resolução e silhueta](docs/PERFIS-GEOMETRIA-PESCADOR.md).

## Desenvolvimento e testes

```powershell
npm ci
./.venv/Scripts/python.exe -m pytest -q
node --test (Get-ChildItem tests -Filter '*.mjs' | ForEach-Object {$_.FullName})
npm run check
./.venv/Scripts/python.exe -m pip check
```

A última verificação registrada passou em **188 testes Python e 30 JavaScript**. Os testes automatizados verificam processamento, exportação, escala, topologia, projeção, progresso e comportamento da interface. Eles não comprovam qualidade visual da reconstrução neural; essa avaliação requer geração real na GPU e inspeção em vários ângulos.

Ensaios de geometria, sem pintura ou redução:

```powershell
./.venv/Scripts/python.exe scripts/benchmark_dense_multiview.py data/models/ID-DO-CONTROLE data/experiments/nova-pasta --resolution 384 --variant standard
```

O comando exige uma geração local anterior com referências preparadas. Guarda parâmetros, hashes das imagens, memória, tempo, malha bruta e malha limpa. Use uma pasta nova por ensaio. Dados locais e pesos não estão no Git.

## Organização

```text
app/        API, integração dos motores, geometria, texturas e refinamentos
web/        Interface e visualizador Three.js
scripts/    Workers, comparações, benchmarks e validação no Godot
tests/      Testes Python e JavaScript
docs/       Estratégias, resultados observados e variantes recusadas
data/       Referências e resultados locais; ignorado pelo Git
vendor/     Checkouts dos motores; instalado localmente e ignorado pelo Git
```

O protótipo anterior de sprites permanece disponível no código; o foco atual é imagem para modelo 3D. Veja [o histórico de sprites](docs/SPRITES.md).

O [plano de implementação](docs/PLANO-IMPLEMENTACAO.md) registra o que foi implementado, o que passou nos testes e as pendências restantes. A capivara também foi avaliada com [câmeras fixas e recalibradas](docs/PERFIS-GEOMETRIA-CAPIVARA.md).

## Evolução em andamento

1. Validar a geometria detalhada antes de escolher o orçamento para jogos.
2. Comparar perfis com gato, capivara e pescador, registrando melhorias e regressões.
3. Refinar separação de elementos, profundidade e proporções.
4. Preservar relevo ao criar LODs e validar os materiais na engine.
5. Refinar pintura por elemento e coerência entre vistas.
6. Preparar peças e pivôs para animação, em uma etapa posterior.

Consulte [a progressão](docs/PROGRESSAO.md), [os ensaios de extração densa](docs/EXTRACAO-DENSA.md), [a comparação externa e a estratégia](docs/COMPARACAO-MESHY-E-GEOMETRIA.md) e [o refinamento do pescador](docs/EVOLUCAO-PESCADOR.md). Os relatórios podem mencionar caminhos em `data/`: são evidências locais, não arquivos distribuídos neste repositório.

As mudanças passam a ser registradas com commits e push neste repositório. Variantes experimentais devem ficar identificadas e só substituir o fluxo padrão após comparação e verificação.

## Componentes e licenças

Este projeto integra modelos e bibliotecas de terceiros; não treinou um modelo fundacional próprio. Os pesos, ambientes virtuais, uploads, anexos pessoais e resultados gerados não são enviados ao Git.

Consulte [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) para fontes, avisos e links dos termos dos motores e pesos. O manifesto npm existente declara ISC, mas ainda não há arquivo LICENSE próprio na raiz. Essa declaração não substitui as licenças dos componentes externos.

O refinamento experimental do estepe identifica componentes em três vistas e preserva geometria e atributos dos LODs. A limpeza é parcial; emendas amplas continuam pendentes. Veja [componentes, controles e próximos passos](docs/COMPONENTES-E-ESTEPE.md), [reconstrução lateral](docs/RECONSTRUCAO-LATERAL.md) e [ensaios de pintura em outros objetos](docs/TESTE-CEGO-PINTURA.md).

A pipeline distingue etapas reutilizadas de novas execuções e oferece contornos, paleta e volume sem textura. A separação de painéis da carroceria foi testada; a nova pintura foi recusada por degradar desenhos do para-choque. Veja [diagnóstico, comparações e próxima hipótese](docs/CARROCERIA-E-PIPELINE.md).

Janela e lanternas agora orientam um ensaio de alinhamento com vista reservada. Uma vista passou; a outra foi preservada. A pintura candidata protege marcas e contornos, mas emendas grandes permanecem. Veja [comparações, controles e limites](docs/ALINHAMENTO-CARROCERIA.md).

A opção **Avaliar forma e pintura da cabeça** separa os diagnósticos e testa até cinco correções locais com rejeição de regressões entre vistas. As tentativas atuais não corrigiram a duplicação com segurança; os controles foram preservados. Veja [o ciclo, resultados e pendências](docs/CICLO-AVALIACAO-CABECA.md).

A escala comum das vistas reduziu em 10,9% o erro projetado da cabeça da capivara, com pequena perda da silhueta global. Gato e pescador recusaram a mudança. O comparador disponibiliza a candidata cinza em uma revisão isolada; o padrão permanece preservado. A etapa seguinte concluiu dois ensaios de pintura neural na GPU, com um adaptador experimental, mas ambos foram recusados por perda de fidelidade. Consulte [execução, imagens e próximos passos](docs/PINTURA-NEURAL.md). Veja [medidas, eficiência e próximos testes](docs/ESCALA-E-PINTURA-NEURAL.md).

A pintura neural experimental utiliza mapas de normais e posição da mesma malha. As cores abaixo representam orientação e coordenadas; não são a pintura final. Os ensaios permanecem separados do gerador padrão.

![Mapas reais da superfície do pescador para orientar a pintura neural](docs/images/neural-paint/fisher-normals-position.webp)

O bake em 2.048 px, quatro composições protegidas e um ensaio adicional com pescador foram avaliados em oito vistas. As alterações preservaram observações, mas não atingiram ganho suficiente para adoção. Veja [comparações, áreas editadas e próximos refinamentos](docs/BAKE-2K-E-COMPOSICAO.md).

A seleção experimental de fontes por componente agora utiliza referências laterais e separa reconhecimento de contorno da permissão de copiar pintura. O teste alterou somente 63 texels, sem melhorar a região reservada; nenhuma variante foi promovida. Veja [máscaras, comparação real e próximos ajustes](docs/FONTES-POR-COMPONENTE.md).


### Alinhamento conferido em diferentes modelos

O novo ensaio ajusta posição/escala 3D com vistas de treinamento e mede os dois três quartos reservados. No baú, o erro de contorno caiu **30,9% à esquerda e 24,7% à direita** com um único ajuste. Capivara e pescador tiveram ganhos desiguais e foram recusados; o gato se absteve por identificação ambígua da cabeça. O estepe também não passou nos dois sentidos. Nenhuma textura ou GLB principal foi modificado, e a possível duplicação do olho continua pendente.

Abaixo: **referência com contornos projetados**, vermelho antes e verde após o ajuste; não é um novo modelo final renderizado. Veja [método, outras imagens, recusas e próximos passos](docs/CONTORNOS-ENTRE-MODELOS.md).

![Diagnóstico real de alinhamento do baú em dois ângulos reservados](docs/images/component-contours/chest.webp)


As correspondências faciais agora separam ponto livre, ponto na superfície e conferência em outra vista. A capivara não passou no encaixe sobre a malha; gato, pescador e baú impediram aplicação indevida. Duas consultas neurais também confundiram olhos/sobrancelhas. Nenhuma remoção foi promovida. Veja [testes, imagens e limites](docs/CORRESPONDENCIAS-FACIAIS.md). A sequência principal deste README foi substituída pelo pescador, incluindo todas as oito etapas e mapas de normais/posição reais.


### Pilotos seguintes: mestre, região facial e pintura oblíqua

Testamos deformação do mestre e novas fontes de pintura nos quatro modelos, além de duas inferências locais de cabeça e transferências limitadas para o mestre. **Nenhuma variante foi promovida.** No pescador, a transferência segura reduziu menos de 1% do erro reservado da janela facial; a pintura oblíqua não apresentou ganho útil. Uma melhora numérica da máscara da capivara perdeu componentes, reforçando que o critério precisa verificar identidade e presença de elementos. O controle regional foi corrigido para evitar ganhos artificiais causados por recortes.

Referência → mestre original → transferência de 25% → transferência de 50%, em um ensaio não aprovado:

![Pescador: comparações reais das transferências limitadas](docs/images/master-obliques/fisher-transfer.webp)

Veja [experimentos, regressões, outros modelos e próximas decisões](docs/MESTRE-E-OBLIQUAS.md). **258 testes Python passaram.** A aparência única no mestre e a correção da duplicação ainda estão pendentes.
