# Auditoria de pintura e entrega para jogos

![Recortes frontais com a mesma câmera](images/audit/compare.jpg)

## Escopo

A demonstração salva da capivara usava 8 mil triângulos e 1024 px, sem os ajustes regionais. O endereço com o parâmetro model reabre o trabalho salvo. A alteração de opções só afeta a próxima geração. Uma corrida entre a leitura da configuração e a consulta de capacidades podia desmarcar animação e preservação de topologia. A restauração agora aguarda essa consulta. O modo Cor original desativa a iluminação de estúdio e o mapeamento tonal para inspecionar o arquivo.

O estudo e a plataforma compartilham as funções de pintura. A inferência e a projeção básica recebem quatro vistas. As demais referências entram na análise de componentes e nas verificações regionais. Cada reexportação parte do mesmo mestre, da mesma prancha e das observações associadas aos hashes dos oito recortes. A execução passa pela função finish do gerador de produção, incluindo refinamento, redução, textura, animação e empacotamento. Não houve nova inferência neural. O teste isola as etapas posteriores à reconstrução.

Antes da correção de câmera, as 12 malhas coincidiram com o estudo de superfícies em índices de faces e em posições e UVs com tolerância de 0,000001. Onze texturas coincidiram pixel a pixel. A do pescador principal teve uma unidade de diferença em um único canal de um pixel. O novo alinhamento alterou as três texturas do gato sem alterar a geometria.

## Comparação em oito vistas

As versões anteriores do gato, pescador e baú tinham orçamento de 8 mil triângulos e textura de 2048 px. A capivara corresponde à demonstração aberta. As novas versões usam 12 mil triângulos e 1024 px em todos os níveis. A coluna estudo precede o ajuste de câmera. As imagens de cada modelo seguem a ordem da prancha.

| Oito vistas | Erro RGB anterior | Estudo | Reexportado | Bordas sem correspondência antes → depois | Intensidade de bordas relativa antes → depois |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Capivara](images/audit/capy.jpg) | 47,44 | 44,12 | 44,12 | 22,46% → 20,10% | 0,958 → 0,940 |
| [Gato](images/audit/cat.jpg) | 55,12 | 55,65 | 53,35 | 28,24% → 27,73% | 0,964 → 0,931 |
| [Pescador](images/audit/fisher.jpg) | 33,09 | 33,76 | 33,76 | 44,53% → 45,77% | 1,061 → 1,054 |
| [Baú](images/audit/chest.jpg) | 18,89 | 18,69 | 18,69 | 86,92% → 86,10% | 0,842 → 0,821 |

A câmera de inspeção percorre uma órbita fixa sem luz de estúdio. O enquadramento da referência e o das renderizações são normalizados por silhueta. O erro RGB absoluto médio usa a interseção das máscaras com erosão de três pixels, em escala de 0 a 255. A distância de bordas é a fração simétrica de bordas Sobel acima de 18 sem vizinha em três pixels. Padrões repetidos e pequenas diferenças de câmera podem elevar muito essa fração, especialmente no baú. A intensidade relativa compara o gradiente médio com a referência. O valor 1 corresponde à mesma intensidade média, inclusive se as linhas estiverem deslocadas.

## Origem das perdas

![Câmera lateral do estudo e nova tentativa de alinhamento](images/audit/alignment.jpg)

- **Gato.** O ângulo horizontal do perfil esquerdo desviou 8,71° e a elevação foi de −5,72°. Uma busca adicional para perfis de veículos com elevação negativa e desvio superior a 5° trouxe esses ângulos para −2,38° e 1,57°. A sobreposição de silhueta no ajuste passou de 91,60% para 92,72%. Mantendo a geometria, o erro lateral caiu de 56,3 para 45,5. A versão salva anterior ainda fica aproximadamente 4,52 unidades à frente nesse perfil. Persistem problemas no retrovisor e no rosto lateral.
- **Pescador.** O erro aumentou nas oito vistas, sobretudo à direita (+2,19). A última correção de materiais elevou a média de 33,49 para 33,76, embora tenha melhorado a paleta de componentes. O perfil é opcional. A versão anterior continua disponível.
- **Capivara.** A média melhorou, mas a diagonal frontal direita perdeu 1,38 unidade. A última correção de materiais teve efeito global inferior a 0,01 unidade.
- **Baú.** Pouca variação na média e perda de 2,25 unidades no perfil direito.
- **Redução.** Ao comparar os níveis de 12, 6 e 3 mil triângulos sobre uma máscara comum, a variação do erro médio em relação ao principal ficou abaixo de 0,12 unidade. Isso não exclui perdas locais. A correção de câmera e a projeção merecem prioridade. O efeito isolado de trocar 2048 por 1024 px não foi medido.

O relatório sinaliza vistas com piora de cor ou de bordas. Nenhuma geração anterior é substituída. A inspeção não garante aprovação automática de uma nova prancha.

## Reprodução local

Os arquivos de entrada e as observações dos estudos ficam no diretório local data. A reexportação cria novos trabalhos e registra seus identificadores em data/experiments/audit-v1. Os relatórios JSON contêm as métricas por vista e nível.

~~~powershell
.venv\Scripts\python.exe scripts/replay_paint.py
.venv\Scripts\python.exe scripts/audit_paint.py
.venv\Scripts\python.exe scripts/audit_motion.py
~~~

O último comando extrai as cenas dos ZIPs verificados. No projeto game do diretório de auditoria, a importação no Godot 4.7.1 e os scripts check_component_scenes.gd e render_components.gd validaram os 12 arquivos animados com colisores e geraram as capturas. A montagem usa scripts/report_region_shape.py --muzzle --audit.

![Pacotes animados no Godot](images/audit/godot.jpg)
