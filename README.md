# Forma Local · Reconstrução 3D

O Forma Local transforma uma imagem ou uma prancha de oito vistas em um modelo 3D texturizado. A geração utiliza a GPU local. O navegador permite acompanhar o processamento, inspecionar o volume em 360° e exportar arquivos para o Godot.

**Validação da versão de referência** — [100 pranchas em cinco categorias](docs/VALIDACAO-BETA.md#resultado-final-da-primeira-rodada). 99 modelos abriram no Godot, uma geração foi interrompida e nenhum caso passou em todos os critérios. A qualidade de pintura e a preservação dos detalhes ainda limitam o uso em jogos. A [avaliação de cor e bordas](docs/VALIDACAO-BETA.md#registro-local-entre-projeção-e-referência) compara as quatro vistas principais com as diagonais e registra os resultados por categoria.

## Estúdio privado local

Na pintura alternativa, os mapas de origem da cabeça e das rodas permitem [detectar sobreposições com o preenchimento](docs/VALIDACAO-BETA.md#cores-por-região-e-origem-da-pintura). Quando disponíveis, o estúdio avalia a restauração dessas áreas e registra a decisão por nível de detalhe. A restauração precisa manter a qualidade em perspectiva e em projeção ortográfica.

Em **Projetos**, cada pessoa pode excluir os próprios projetos e encerrar a conta com a chave de acesso. A exclusão da conta encerra todas as sessões. [Retenção de dados e limites da exclusão](docs/ESTUDIO-PRIVADO.md#dados-e-retenção).

Nas exportações de oito vistas para jogos, o estúdio pode oferecer uma segunda pintura para preencher áreas sem referência visível. O original continua selecionado por padrão. Cada versão tem prévia e pacote próprios. Nas novas exportações com diagnóstico de pintura, um [mapa de origem por nível de detalhe](docs/VALIDACAO-BETA.md#origem-da-cor-de-reserva) identifica áreas sem cobertura que mudaram de cor durante a projeção. A recuperação adicional exige melhora média de cor e preservação de cor e contornos nas oito vistas, com [verificação em perspectiva e em projeção ortográfica](docs/VALIDACAO-BETA.md#concordância-entre-câmeras). [Comparação de nove modelos e limites de uso](docs/PINTURA-LACUNAS.md).

No perfil de veículo do estúdio privado, **Comparar pintura com proteção de traços** solicita uma versão experimental que preserva padrões de alto contraste durante a reprojeção de cor. Requer o atlas de rodas e a animação por componentes. Se a geração confirmar os movimentos das rodas e os três níveis passarem na conferência ortográfica, o resultado oferece um pacote adicional. Letras pequenas podem manter resíduos nas bordas. [Resultados em quatro veículos](docs/VALIDACAO-BETA.md#proteção-de-traços-em-veículos-animados).

O [modo privado 3D](docs/ESTUDIO-PRIVADO.md) reúne contas por chave de acesso, projetos com histórico, fila persistente e métricas por conta. O comando `./estudio-privado.ps1 -Diagnostico` verifica os requisitos locais. A biblioteca deste modo fica separada da instalação individual.

Quando a animação solicitada falha em um humano de braços abertos, o estúdio privado procura o pescoço nas vistas e na malha. Uma segunda tentativa pode adicionar um giro de cabeça nos três níveis de detalhe. [Exemplos de movimento e condições de uso](docs/ESTUDIO-PRIVADO.md#movimento-de-cabeça-em-pose-t).

O estúdio privado verifica a regularidade dos pneus em veículos com quatro rodas animadas. A correção atua no trecho externo da roda e conserva a textura, a carroceria e os pivôs. [Giro em câmera fixa e medidas por nível](docs/PNEUS.md).

Antes da geração com o perfil de veículo, a plataforma compara as proporções dos recortes em fundo claro. Quando frente e traseira parecem mais largas que os dois perfis, surge um aviso para conferir os rótulos das oito vistas. A ordem pode ser corrigida diretamente na prancha. O aviso é opcional e não altera as imagens.

Em novas gerações com oito vistas, o estúdio privado compara as silhuetas da malha com as referências. O aviso de possível inversão entre frente e traseira considera as duas laterais e pelo menos três diagonais da malha final. Uma segunda verificação usa o volume sem pintura e procura concordância entre os dois pares de diagonais opostas e os perfis laterais ou evidência de inversão em pelo menos seis vistas. O arquivo mantém a orientação original.

## Perfis e inspeção de cor

**Comparar pintura paralela** usa as oito vistas de uma prancha no perfil de jogos para gerar uma textura alternativa. A opção fica no estúdio privado e exige mapas normais e ciclo facial desativados. O processamento adicional verifica cor, contornos e marcas de contraste detectadas nos três níveis. Se a comparação passar, o resultado permite alternar entre as pinturas e baixar o pacote correspondente. A original permanece selecionada ao abrir. Quando uma verificação bloqueia a alternativa, o estúdio informa o critério e o nível afetado. Nos pacotes animados aprovados para comparação, a textura alternativa acompanha os três níveis do modelo em movimento. A detecção pode deixar passar falhas em olhos e estampas. Na [comparação de dez modelos](docs/VALIDACAO-BETA.md#cor-de-reserva-e-contornos), a alternativa reduziu o erro de cor nas 80 vistas e preservou ou melhorou os contornos em 63. [Critérios e resultados](docs/VALIDACAO-BETA.md#pintura-paralela-no-estúdio-privado).

**Inspeção interna das rodas** verifica a cor usada para fechar as peças de novas pinturas alternativas com rodas animadas. A tela indica os níveis com mudança acentuada ou sem confirmação da amostra. O [relatório por nível](docs/VALIDACAO-BETA.md#inspeção-das-superfícies-internas) registra a comparação. A pintura original continua disponível.

No estúdio privado, **Comparar pintura seletiva** oferece uma alternativa quando o preenchimento compromete contornos ou nitidez. A tela identifica as vistas com áreas preservadas. A opção aparece em novas gerações compatíveis com os três níveis de detalhe. A prévia e o pacote para Godot acompanham a seleção. A abertura padrão mantém a pintura original. A opção é experimental e pode deixar manchas em áreas sem cobertura. [Critérios e resultados](docs/VALIDACAO-BETA.md#pintura-seletiva-por-vista).

Em novas gerações multivista para jogos, o estúdio privado pode oferecer **Testar pintura dos vãos**. Essa opção experimental procura aberturas entre peças finas para evitar que o fundo branco contamine a textura. A prévia e o pacote para Godot acompanham a versão selecionada. A original permanece disponível. [Critérios e limitações da comparação](docs/PINTURA-LACUNAS.md#pintura-dos-vãos).

No motor **Prancha 4 × 2**, os perfis **Personagem ou objeto** e **Veículo com personagem** preparam a próxima geração com 12 mil triângulos no nível principal, textura de 1024 px nos três níveis, escala de 2 m e solicitação de animações. O perfil de veículo ativa também a pintura lateral das rodas. A validação das peças determina se o pacote terá animação.

A análise usa oito referências. A reconstrução inicial e a projeção principal utilizam frente, traseira e perfis. O botão **Cor original** exibe a textura sem as luzes de estúdio. As opções do formulário só alteram novas gerações. [Auditoria de fidelidade e limites](docs/AUDITORIA-PINTURA.md).

**Comparar projeções e recuperar nitidez** é uma opção experimental dos dois perfis. O sistema alinha detalhes locais nas oito vistas, compara cinco pinturas com a textura de entrada e seleciona uma versão por nível de detalhe. A textura de entrada permanece quando nenhuma alternativa atende aos limites de cor, contornos e nitidez. A geometria e os pivôs permanecem intactos. [Critérios e resultados por modelo](docs/PROJECAO-REGIONAL.md).

**Testar nitidez adaptativa e proteção facial** acrescenta duas alternativas de pintura e uma tentativa de correção localizada quando há conflito no rosto. A comparação considera o contraste da referência, as regiões faciais frontais e a presença de pares de rodas nos dois perfis. A opção experimental fica desligada nos dois perfis de geração. O resumo informa quantos níveis receberam a correção. [Comparação dos quatro modelos](docs/NITIDEZ-ADAPTATIVA.md).

**Ajustar orelhas, bigodes, focinho e acessórios** testa alterações independentes na malha durante a exportação. A opção experimental exige análise de cabeça e fica desligada por padrão. A validação usa as silhuetas das oito vistas e mantém a textura existente. [Comparações sem pintura e mapas de deslocamento](docs/GEOMETRIA-POR-PARTES.md).

O [estudo de segmentação volumétrica](docs/VOLUMES.md) exporta máscaras frontais e GLBs com volumes fechados para inspeção. O protótipo é executado por script e preserva os modelos de jogo existentes.

O [acabamento de peças independentes](docs/ACABAMENTO-PECAS.md) gera máscaras nas oito vistas, estima o acabamento interno e exporta GLBs com textura e movimento local. O estudo por script abrange gato, capivara e pescador, com um baú como controle estático. A geração padrão do navegador permanece inalterada.

O [estudo de refinamento neural local](docs/DETALHE-LOCAL.md) usa a GPU para segmentar componentes e ajustar proporções. Inclui dois controles sintéticos com forma conhecida e comparações de pintura em movimento. O experimento preservou a geometria dos quatro modelos anteriores e permanece separado do navegador.

O [estudo de profundidade em oito vistas](docs/PROFUNDIDADE-COMPONENTES.md) disponibiliza um refinador experimental por componente, executado separadamente da interface. Inclui dois personagens sintéticos reproduzíveis e mapas de profundidade dos modelos exportados.

O [refinamento volumétrico por peça](docs/VOLUMES-INDEPENDENTES.md) cria superfícies fechadas para regiões ausentes, atribui cor por vértice e exporta componentes separados no GLB. A avaliação experimental inclui 11 modelos importados no Godot. A execução é independente do navegador.

O [estudo de peças completas](docs/PECAS-COMPLETAS.md) usa Grounding DINO e SAM locais para associar máscaras em oito vistas. A avaliação inclui 30 volumes candidatos exportados separadamente e uma correção de textura no pescador. A geração de peças permanece experimental, sem substituição automática na interface.

O [estudo de montagem e articulação](docs/MONTAGEM-E-GESTOS.md) exporta o triciclo com caixa, banco, guidão e três rodas independentes. O clipe `Roll` preserva os eixos durante a rotação. O coelho e o urso incluem o clipe `Look` para cabeça e orelhas. Essas rotinas experimentais são executadas separadamente da interface e foram verificadas no Godot 4.7.1.

![Rotação das rodas do triciclo com marcadores de inspeção](docs/images/cargo/giro.gif)

![Movimento de cabeça e orelhas nos controles sintéticos](docs/images/cargo/gestos.gif)

Animações individuais para celular · [Coelho](docs/images/cargo/coelho.gif) · [Urso](docs/images/cargo/urso.gif) · [Triciclo](docs/images/cargo/giro.gif)

O [estudo de articulação do pescoço](docs/MONTAGEM-E-GESTOS.md#articulação-do-pescoço) aplica o giro da cabeça a três modelos texturizados. O Godot reproduziu 33 poses de cada versão. Os arquivos experimentais ficam separados da geração padrão.

| [Capivara](docs/images/cargo/capivara.gif) | [Gato](docs/images/cargo/gato.gif) | [Pescador](docs/images/cargo/pescador.gif) |
|---|---|---|
| ![Capivara](docs/images/cargo/capivara.gif) | ![Gato](docs/images/cargo/gato.gif) | ![Pescador](docs/images/cargo/pescador.gif) |

Quando a projeção regional e o ajuste de geometria por partes estão ativos, a exportação verifica a pintura em oito vistas. Se o ajuste ultrapassar os limites de cor, contornos ou contraste, o sistema testa até cinco alternativas nas peças envolvidas. A geometria anterior permanece quando nenhuma alternativa passa. A nitidez adaptativa acrescenta a avaliação das regiões faciais detectadas. [Critérios e resultados nos quatro controles](docs/PLANO-BETA.md#evidência-do-controle-conjunto-de-forma-e-pintura).

**Corrigir emendas de textura no corpo** é uma opção experimental da projeção regional. A rotina compara as cores nas duas bordas de um mesmo corte da textura e preserva transições de alto contraste. A opção começa desativada. [Comparação entre referência, mestre 3D e níveis de detalhe do pacote Godot](docs/QUALIDADE-PACOTE.md).

**Conferir diagonais e ajustar a pintura** testa câmeras em perspectiva e ortográficas, com a projeção regional ativa. A opção experimental sinaliza possíveis trocas de lado, preserva a ordem da prancha e verifica as alternativas de cor nas câmeras originais e ajustadas. [Comparação das vistas diagonais](docs/QUALIDADE-PACOTE.md#orientação-e-enquadramento).

**Animar a cabeça do passageiro** complementa a opção **Preparar peças animadas** em veículos de quatro rodas com personagem no teto. O sistema procura a cabeça na vista frontal e nos dois perfis. Quando a posição e a deformação são validadas nos três níveis, o clipe de rotação das rodas também movimenta a cabeça. [Validação dos movimentos e colisores no Godot](docs/MONTAGEM-E-GESTOS.md#passageiro-e-rodas).

| [Gato e rodas](docs/images/cargo/gato-rodas.gif) | [Capivara e rodas](docs/images/cargo/capivara-rodas.gif) |
|---|---|
| ![Gato no veículo em movimento](docs/images/cargo/gato-rodas.gif) | ![Capivara no veículo em movimento](docs/images/cargo/capivara-rodas.gif) |

## Resultados no Godot

![Pescador, baú aberto, gato e capivara em cenas do Godot](docs/images/projection/godot.jpg)

Capturas do Godot 4.7.1 no desktop, com o nível de maior detalhe do pacote otimizado. Os quatro modelos têm três níveis de detalhe cada. As 12 cenas foram carregadas com animação e colisores.

| Modelo | Movimento disponível | Corpos de colisão por cena |
| --- | --- | ---: |
| Pescador | Cabeça, braços e pernas com esqueleto | 10 |
| Baú | Tampa articulada e interior aberto | 2 |
| Gato e capivara | Quatro rodas com pivôs individuais e cabeça opcional | 5 ou 6 |

A cabeça da capivara apresenta erro médio de largura de **1,59%** na vista frontal e **2,27%** no perfil esquerdo, em relação à largura total da silhueta em cada vista. A medida descreve o contorno em 27 alturas. Olhos, focinho e pintura exigem inspeção visual.

## Funcionalidades disponíveis

- Importação de PNG, JPG e WebP, com remoção local de fundo.
- Reconstrução de uma imagem com TripoSR ou Hunyuan 2mini experimental.
- Prancha multivista 4 × 2 com conferência manual da ordem das oito vistas.
- Prévia 3D com órbita, zoom, malha e comparação entre referência e resultado.
- Comparação do volume original, antes dos refinamentos e da redução.
- Etapas reais de processamento, contornos, profundidade estimada, histórico e diagnósticos.
- Texturas UV, malha densa por padrão, LODs opcionais e colisão convexa separada.
- Exportação em GLB com Y para cima, escala em metros e base no chão.
- Refinamentos experimentais de rosto e rodas, com rejeição de hipóteses incompatíveis.

### Recursos experimentais para pranchas

**Comparar pares de olhos** aparece no estúdio privado quando a referência tem olhos em arco e a superfície contém dois pares semelhantes. O painel mostra a referência, o modelo original e duas prévias com apenas um par em cinco ângulos. A análise aceita texturas quadradas de até 2048 pixels por lado. Quando o focinho é reconhecido e a quantidade de traços confere nas cinco vistas, uma coluna adicional mostra os olhos reposicionados. Cada ângulo indica o [desvio médio dos centros dos olhos](docs/VALIDACAO-BETA.md#posição-dos-olhos-e-volume-facial) em relação à referência alinhada em 512 × 512 pixels. O GLB experimental dessa coluna contém apenas o modelo principal. Quando a faixa acima dos olhos é uniforme na referência e a nova pintura clareia um risco escuro visível, [Testa ajustada](docs/VALIDACAO-BETA.md#continuidade-da-pintura-na-testa) oferece uma segunda prévia e um GLB independente. O pacote original permanece intacto. [Comparações no Godot](docs/VALIDACAO-BETA.md#visibilidade-dos-olhos-reposicionados).

**Proteção de boca, focinho e bigodes** preserva a pintura original dessas regiões antes da avaliação da pintura paralela. A identificação exige olhos em arco e uma marca central ou um par de narinas compatível com a referência. A proteção lateral exige dois traços em cada perfil. O recurso conserva o que já existe na textura e não reconstrói traços ausentes. [Critérios e cobertura](docs/VALIDACAO-BETA.md#proteção-do-focinho-e-das-bochechas).

**Proteção de traços dos olhos** compara a pintura paralela com a original em cada nível de detalhe. Quando reconhece os olhos na prancha, o estúdio privado procura traços semelhantes nas duas pinturas e bloqueia a alternativa se detectar aumento de marcas ausentes ou extras em uma vista. A mensagem indica o nível afetado. O método pode perder traços deformados. [Cobertura e critérios](docs/VALIDACAO-BETA.md#aplicação-única-dos-olhos).

**Comparação de silhuetas** mostra, em oito ângulos, a área comum entre a prancha e o modelo, as regiões exclusivas da referência e as regiões exclusivas do modelo. O estúdio privado compara o enquadramento inicial com uma câmera ajustada pelo contorno. A porcentagem informa a sobreposição das silhuetas. O ajuste é apenas visual e preserva o arquivo exportado. [Resultados e limites da calibração](docs/VALIDACAO-BETA.md#calibração-pela-silhueta).

**Posição dos olhos em 3D** identifica cada lado pela imagem frontal. Nas pranchas reconhecidas, o painel informa se as marcas admitem uma posição comum na superfície visível, se falta confirmar o encaixe ou se as próprias vistas divergem nas câmeras estimadas. A análise preserva a geometria e a textura. [Método e resultados](docs/VALIDACAO-BETA.md#posição-tridimensional-dos-olhos).

**Inspeção dos olhos** apresenta recortes ampliados da referência e da textura do modelo original em cinco ângulos no estúdio privado. O painel aparece em novas gerações quando há um par frontal de arcos escuros ou pontos verticais com sobrancelhas e marcas compatíveis nas diagonais e nos perfis. A comparação usa câmeras aproximadas. O painel fica fora do pacote do Godot e preserva a pintura original. [Cobertura e limites](docs/VALIDACAO-BETA.md#inspeção-de-olhos-desenhados).

No estúdio privado, **Comparar proporções e pintura** cria uma segunda versão no perfil de jogos para pranchas de oito vistas. O ajuste recalcula a forma, a textura e a colisão nos três níveis de detalhe. Aceita modelos estáticos ou com quatro rodas articuladas, sem mapas de normais ou ciclo facial. O resultado original permanece disponível.

A alternativa aparece quando passa pelos controles de silhueta, cor e contornos em todas as vistas e pela verificação interna das rodas quando aplicável. O comparador permite alternar entre o modelo principal e os dois níveis reduzidos no mesmo ângulo. Ele destaca as vistas com sobreposição de marcas abaixo de 65% e abre a de menor pontuação quando há alerta. Uma vista sem marca mensurável continua sem classificação. A [avaliação dos pacotes](docs/VALIDACAO-BETA.md#comparação-de-proporções-no-estúdio) inclui resultados no Godot e limites da comparação.

- **Refinar cabeça, roupas e acessórios** avalia a forma e a continuidade da pintura por nível de detalhe. A opção experimental exige oito vistas, modo de jogos, superfície suave e mapas de normais desativados. A detecção exige orelhas confirmadas na frente e nos dois perfis. As máscaras de olhos, pele ou pelagem, focinho, cabelo e roupa permitem corrigir cores separadamente. Em 12 comparações dos olhos do gato e da capivara com os perfis, o erro médio de paleta é de 5,79 em escala de 0 a 255. [Máscaras e critérios](docs/SUPERFICIES.md). Em chapéus com contraste confirmado em pelo menos seis vistas, a segmentação separa copa, faixa e aba e recupera pequenas interrupções de cor e contorno. [Segmentação por material](docs/MATERIAIS.md). Na região superior dos GLBs principais, a diferença média entre as cores dos dois lados das emendas é de 1,85 no pescador, 4,71 no gato e 5,68 na capivara, em escala de 0 a 255. [Método de medição e limites](docs/ORELHAS-ACESSORIOS.md).
- **Ajustar proporções da cabeça** modifica largura e profundidade na região superior de personagens sobre veículos. O sistema avalia a profundidade do focinho, boca e olhos. Em retratos sem veículo com olhos e boca confirmados, o ajuste do nariz usa os dois perfis e as diagonais frontais. Nos níveis de jogo, a transferência de relevo exige mapas de normais desativados.
- **Pintar rodas pelas vistas laterais** usa uma referência por roda, com transição na borda do pneu. Requer duas rodas reconhecidas de cada lado.
- **Projeção facial única** utiliza uma fonte frontal para os traços do rosto em personagens sobre veículos. Em retratos sem veículo a projeção local cobre a região do nariz. Os contornos dos olhos podem complementar o detector. Quando dois pares de bigodes são confirmados, cada bochecha recebe a textura do perfil correspondente.
- **Preparar peças animadas** gera cenas adicionais em modelos compatíveis. A vara pode acompanhar o antebraço e a bolsa pode receber influência do tronco. Ambos permanecem integrados à malha.
- **Preservar topologia** e **Manter resolução da textura nos níveis leves** permitem controlar a redução para jogos.

## Etapas de geração do pescador

### 1. Separação e conferência das vistas

A prancha é dividida em oito imagens, com remoção de fundo e conferência da ordem. No fluxo atual, quatro vistas cardinais condicionam a geometria. As demais também ajudam nos diagnósticos e refinamentos.

![Oito vistas recortadas e preparadas](docs/images/pipeline/01-referencias.webp)

### 2. Análise de bordas e contornos

O limite do objeto e as bordas da imagem são destacados para inspeção. Esse mapa auxiliar não é um condicionamento neural extra nem uma garantia de reconstrução correta.

![Contornos e bordas observados nas referências](docs/images/pipeline/02-bordas.webp)

### 3. Caracterização das cores

A paleta mostra cores medidas dos pixels do objeto. A pintura posterior ainda precisa respeitar a identidade das peças e a visibilidade entre vistas.

![Paletas medidas e referências correspondentes](docs/images/pipeline/03-paleta.webp)

### 4. Reconstrução do volume sem pintura

A superfície estimada pode ser explorada em 3D antes da textura. Isso ajuda a distinguir defeitos de forma de problemas introduzidos na pintura.

![Volume real reconstruído, com material cinza](docs/images/pipeline/04-volume.webp)

### 5. Profundidade relativa da superfície

O mapa representa a profundidade da superfície reconstruída em relação à câmera. Não mede distâncias físicas reais a partir do desenho.

![Profundidade relativa calculada da malha](docs/images/pipeline/05-profundidade.webp)

### 6. Identificação de regiões e alinhamento

Modelos locais propõem partes e máscaras. As regiões destacadas são hipóteses. Podem confundir acessórios, outras faces ou o próprio veículo e precisam passar por verificações.

![Hipóteses de regiões da cabeça nas referências](docs/images/pipeline/06-regioes.webp)

### 7. Projeção da pintura na superfície

As imagens são projetadas nas partes visíveis e exportadas como textura UV. O volume denso do pescador tem 224.166 triângulos.

![Malha densa preservada antes e depois da pintura UV](docs/images/regional-profiles/fisher-dense-uv.webp)

## Requisitos

Ambiente verificado: **Windows, Python 3.12.8, GPU NVIDIA RTX 3050 Laptop com 6 GB de VRAM, 64 GB de RAM e Node.js 22**. Essa configuração descreve os testes locais, não um requisito mínimo garantido.

Instale Python 3.12, Git e os drivers NVIDIA. Node.js é necessário para os testes JavaScript e a manutenção das dependências do visualizador. A inferência usa PyTorch 2.8 com CUDA 12.6. A instalação fixa está em `requirements-lock.txt`. Outras plataformas ainda não foram validadas.

Reserve espaço para o ambiente Python e os pesos dos motores. Cada variante multivista Hunyuan baixa aproximadamente 4,93 GB de pesos, além dos componentes auxiliares. É necessária internet na instalação e no primeiro uso de cada componente.

## Instalação e execução

```powershell
git clone https://github.com/BrunoDanielPF/gerador-3D.git
cd gerador-3D
./instalar.ps1
./iniciar.ps1
```

Abra **http://127.0.0.1:8765**. O servidor permanece em localhost. Não é um serviço público com autenticação e isolamento entre usuários.

O instalador cria `.venv`, instala as dependências e obtém o código oficial TripoSR no commit fixado. Não altera o Python global. Os módulos Three.js e sua licença já estão em `web/vendor/three/`. Não dependem de CDN.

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
3. Defina nome, dimensão e resolução. O orçamento de triângulos só se aplica ao selecionar otimização para jogos.
4. Gere e acompanhe as etapas reais do processamento.
5. Revise todos os lados. Use **Comparar referência e 3D** e **Volume original · antes da redução** para inspecionar perdas de forma.
6. Baixe o pacote e configure os modelos na sua cena Godot.

No modo opcional **Otimizar para jogos**, os perfis sugerem 1.500/3.000/8.000 triângulos para mobile/navegador/desktop. Esses orçamentos não limitam a inferência nem se aplicam ao modo padrão **Preservar malha densa**. A malha densa pode gerar arquivos maiores. O orçamento otimizado não garante desempenho por dispositivo.

### Preparar uma prancha multivista

Use uma grade de quatro colunas e duas linhas, mantendo o mesmo objeto, pose, peças, proporções e iluminação:

| Linha | Coluna 1 | Coluna 2 | Coluna 3 | Coluna 4 |
| --- | --- | --- | --- | --- |
| Superior | Frente | Frente 3/4 esquerda | Lateral esquerda | Traseira 3/4 esquerda |
| Inferior | Traseira | Traseira 3/4 direita | Lateral direita | Frente 3/4 direita |

Reserve os 16% inferiores de cada célula para legenda ou margem. Confira e, se necessário, corrija os rótulos dos recortes na interface antes de confirmar a ordem.

No fluxo padrão multivista, **frente, traseira e laterais** condicionam a geometria e a textura. As quatro vistas intermediárias ajudam na inspeção e em experimentos. A prancha de oito células não significa que oito imagens sejam fornecidas diretamente ao motor neural.

Prefira vistas maiores e coerentes. Mais ângulos não corrigem desenhos contraditórios automaticamente.

## Arquivos exportados

| Arquivo | Conteúdo |
| --- | --- |
| `model.glb` | Modelo principal com textura UV ou cores nos vértices |
| `model-lod1.glb`, `model-lod2.glb` | Versões menores, somente no modo de otimização |
| `model-high.glb` | Volume reconstruído antes dos refinamentos e da redução |
| `model-regional.glb` | Malha densa com ajuste regional aprovado |
| `motion-*.glb`, `motion-*.tscn`, `motion_body.gd` | Animação e cenas com colisores quando disponíveis |
| `collision.glb` | Colisão convexa aproximada, separada |
| `model-texture.png` e variantes | Texturas dos níveis de detalhe |
| `model-normal.png` e variantes | Mapas de normais opcionais, também incorporados no GLB |
| `reference*.png` | Referências utilizadas na reconstrução |
| `metadata.json`, `quality-report.json` | Parâmetros, medidas reais e diagnósticos disponíveis |
| `process.json`, `process/`, `diagnostics/` | Histórico e artefatos das etapas disponíveis |
| `GODOT.md`, `godot-asset.zip` | Instruções e pacote para importação |

Para animações e colisores, mantenha os GLBs e o script ao lado das cenas e abra `motion-0.tscn`. Para modelos estáticos, importe o GLB em uma cena 3D. Os LODs não fazem troca automática, e a colisão estática precisa ser vinculada ao corpo físico. Confira a direção frontal, a escala e o encaixe da colisão. Materiais com cores nos vértices precisam usá-las como albedo.

## Limitações atuais

As regiões ocultas são estimadas. Desenhos inconsistentes entre vistas podem causar emendas, distorções e duplicação de detalhes. A separação automática de partes depende do reconhecimento e da geometria disponível. Os colisores são aproximações. O desempenho em celulares físicos ainda requer validação.

## Desenvolvimento e testes

```powershell
npm ci
./.venv/Scripts/python.exe -m pytest -q
node --test (Get-ChildItem tests -Filter '*.mjs' | ForEach-Object {$_.FullName})
npm run check
./.venv/Scripts/python.exe -m pip check
```

## Documentação técnica

[Visibilidade e retratos](docs/VISIBILIDADE-RETRATOS.md) · [Regiões faciais](docs/REGIOES-FACIAIS.md) · [Forma e pintura do rosto](docs/FOCINHO.md) · [Reconstrução regional e medições](docs/RECONSTRUCAO-REGIONAL.md) · [Plano de pesquisa](docs/PLANO-EVOLUCAO-RECONSTRUCAO.md) · [Histórico de estudos](RESEARCH.md)

## Componentes e licenças

O projeto integra modelos e bibliotecas de terceiros. Não treinou um modelo fundacional próprio. Pesos, ambientes virtuais, uploads, anexos pessoais e resultados completos não são enviados ao Git.

[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) reúne fontes, avisos e termos dos motores e pesos. O manifesto npm declara ISC. Não há arquivo LICENSE próprio na raiz. Essa declaração não substitui as licenças dos componentes externos.
