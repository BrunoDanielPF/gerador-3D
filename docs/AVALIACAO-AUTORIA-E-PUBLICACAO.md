# Avaliação separada: autoria, mercado e publicação

Atualização posterior à avaliação: o código foi publicado a pedido do
responsável no repositório `BrunoDanielPF/gerador-3D`. Consulte
[o registro de publicação e validação do clone](PUBLICACAO-GITHUB.md).
As observações abaixo descrevem o estado anterior à primeira publicação;
a publicação do código não representa o lançamento de um serviço hospedado.

Consulta em 9 de dezembro de 2026. Esta avaliação não altera o gerador,
os parâmetros dos testes nem a fila de refinamento. Não é uma busca exaustiva
de anterioridade ou uma aprovação jurídica de distribuição.

## Conclusão

Há desenvolvimento próprio no aplicativo e no fluxo de análise/refinamento,
mas o projeto usa modelos de IA e bibliotecas de terceiros. Não há evidência
para afirmar que a solução seja inédita no mercado. A versão atual é um
protótipo funcional de pesquisa e desenvolvimento; uma abertura geral da
geração ainda não está preparada. O caminho mais adequado a avaliar é um
alpha com poucos testadores, instalação local e licenças atendidas.

## Desenvolvimento próprio e componentes externos

O trabalho no workspace inclui interface, conferência da prancha, integração
local da GPU, processamento das referências, projeção de textura, calibração
e validação cruzada, experimentos por peça, comparações, histórico e exportação
para Godot com LODs e colisão. Isso é desenvolvimento de produto próprio.
Não foi treinado um modelo fundacional próprio nem substituídos os direitos
dos autores dos motores utilizados.

| Componente | Origem / situação observada |
| --- | --- |
| Geometria multivista usada nos testes | Tencent Hunyuan3D-2mv Turbo, revisão `3a761b539b29fe4ff64714813aa9560fd66f5de0` |
| Alternativa de reconstrução de uma imagem | TripoSR, código e pesos publicados sob MIT |
| Detecção de partes | Grounding DINO Tiny, de terceiros |
| Segmentação | SAM ViT Base, de terceiros |
| Visualização | Three.js e GLB/glTF |
| Demais dependências | Exigem inventário de licenças, incluindo versões transitivas e pesos |

O `package.json` contém `license: ISC`, mas isso não licencia os pesos nem
elimina obrigações externas. Não foi encontrado um arquivo de licença do
projeto na raiz. O repositório local ainda não tem commits. Definir a licença
do nosso código é uma decisão separada de publicar a aplicação ou seus pesos.

Fontes: [TripoSR oficial](https://github.com/VAST-AI-Research/TripoSR),
[SAM](https://huggingface.co/facebook/sam-vit-base/blob/main/README.md),
[Grounding DINO](https://huggingface.co/IDEA-Research/grounding-dino-tiny/blob/main/README.md).

## Comparação de mercado

Já existem geração de 3D por imagem, uso de múltiplas referências, redução
de polígonos, texturização e ferramentas para jogos. Há também aplicações
locais com GPU e exportação GLB. Portanto, execução local e suporte a Godot
não devem ser anunciados como exclusividades comprovadas.

| Referência consultada | Sobreposição com nossa proposta |
| --- | --- |
| [Meshy](https://www.meshy.ai/features/image-to-3d) | Imagem para 3D, low poly, texturas multivista e fluxos para jogos/Godot |
| [Tripo](https://www.tripo3d.ai/) | Imagem para 3D e referências multivista |
| [Modelado](https://github.com/alegauss/modelado) | Aplicação Windows, IA local, visualizador e exportação GLB, entre outros formatos |

Essas páginas descrevem capacidades anunciadas pelos próprios fornecedores;
não executamos os concorrentes com nossas pranchas nem comprovamos qualidade
relativa. Não há base para anunciar superioridade ou ausência de concorrência.

Um posicionamento a testar é oferecer um fluxo em português, local, voltado a
desenvolvedores Godot, com diagnóstico compreensível, comparação de referências
e refinamento por peça. São potenciais diferenciais de experiência e foco,
cujo valor precisa ser validado com usuários e comparação prática.

## Licença que exige atenção antes de distribuir

Foi conferida a [licença dos pesos da revisão usada](https://huggingface.co/tencent/Hunyuan3D-2mv/blob/3a761b539b29fe4ff64714813aa9560fd66f5de0/LICENSE)
e a licença presente no checkout local. A licença Hunyuan 3D 2.0 limita o
território, excluindo União Europeia, Reino Unido e Coreia do Sul. Suas
cláusulas tratam de distribuição, serviços hospedados e também resultados.
Exige avisos e condições de uso, além de termos comerciais específicos.
Não é autorização irrestrita para lançar mundialmente. O lançamento deve
definir território e forma de disponibilização, conferir o texto aplicável e
cumprir as obrigações antes de abrir acesso. TripoSR possui termos diferentes;
isso não regulariza automaticamente um produto que também usa Hunyuan.

## Estado de publicação

| Forma de disponibilizar | Avaliação atual |
| --- | --- |
| Apresentar a proposta do produto e coletar interesse | Viável, com alegações compatíveis com o protótipo e atenção aos materiais demonstrados |
| Teste local com pequeno grupo | Próximo passo possível depois da preparação de licença, pacote e instruções |
| Repositório público | Preparar licença, avisos, histórico e exclusões de arquivos locais antes de publicar |
| Serviço de geração aberto na internet | Não preparado no estado atual |
| Produto anunciado como final e com modelos prontos para produção | Não sustentado pelos testes atuais |

O backend é FastAPI/Python/PyTorch e usa a GPU do computador onde roda o
servidor. Publicar apenas a interface não faz a geração usar a GPU de cada
visitante. Para manter essa proposta, cada testador precisa de uma instalação
local ou de outro mecanismo local que ainda precisaria ser empacotado.

A inspeção dos pontos de entrada atuais não encontrou autenticação nem
autorização por usuário para os modelos. Os arquivos são atendidos por
rotas estáticas compartilhadas. Isso não constitui uma auditoria de segurança
completa, mas já impede recomendar expor o servidor local diretamente como
serviço público. Um serviço hospedado requer isolamento de arquivos, controle
de acesso, limites de uso/armazenamento, fila de GPU e política de dados.

Antes de publicar o código, revisar `.codex-attachments/` e `output/`, que
aparecem como arquivos não rastreados e não estão cobertos pelas exclusões
atuais de `data/`. Não apagar esses arquivos; preparar uma distribuição limpa.

## Pendências concretas para um alpha

1. Resolver licença do código, avisos de terceiros, termos dos modelos e
   território permitido; revisar direitos das imagens demonstrativas.
2. Preparar uma instalação reproduzível e verificar em outra máquina limpa,
   com requisitos de hardware e download dos pesos claramente indicados.
3. Corrigir ou bloquear na exportação os LODs inválidos; indicar fallbacks
   e limitações visuais, sem prometer fidelidade total ou animação existente.
4. Testar outros objetos, paletas e composições, mantendo casos reservados.
5. Se o destino for um serviço web, preparar a arquitetura para usuários
   distintos antes de expor endpoints ou arquivos do backend.

## Fila técnica preservada

O teste do gato continua registrado como regressão. As prioridades permanecem:
separar personagem e veículo, generalizar a validação de topologia por peça
e LOD e restringir a pintura às regiões compatíveis. Esta avaliação não
promove experimentos à geração final nem muda seus critérios de aprovação.
