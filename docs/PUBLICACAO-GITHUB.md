# Código publicado e validação do clone

Registro de 9 de dezembro de 2026.

Repositório: https://github.com/BrunoDanielPF/gerador-3D

## Histórico inicial

- `47ce3a0`: primeira publicação do aplicativo, testes, documentação e fluxo
  de experimentos, com README de instalação/uso e avisos de terceiros.
- `141c16b`: câmeras auxiliares independentes do checkout opcional do
  Hunyuan e comparação densa sem dependência do relatório privado do gato.

A pasta principal de desenvolvimento continua sendo a área de trabalho
original, agora na branch `main`, com `origin` apontando para esse GitHub.
Foi realizado um clone separado do remoto e conferido o mesmo commit.
As alterações seguintes são registradas em commits e enviadas por push.

## Arquivos publicados

Foram enviados os fontes da aplicação, interface, scripts, testes,
instaladores, documentação e módulos do Three.js com o aviso MIT incluído.
A primeira publicação contém 151 arquivos, aproximadamente 3,96 MB antes
da compactação Git. Não foram enviados anexos pessoais, uploads, saídas de
geração, ambientes Python, dependências instaladas, pesos ou checkouts dos
motores. Uma busca por padrões de credenciais não encontrou ocorrências;
isso não constitui uma auditoria completa de segurança.

O remoto já estava público. A publicação do código não implantou um serviço
de geração na internet; a execução continua local em `127.0.0.1`.

## Verificação reproduzida

No primeiro clone, dois testes falharam porque uma câmera auxiliar dependia
de um arquivo do checkout opcional Hunyuan. O cálculo foi substituído por
um referencial esférico analítico, com teste de orientação e polos. O
comparador também passou a ter câmeras genéricas ou configuração JSON
explícita, sem consultar um arquivo de experimento específico da máquina.

Depois da correção, no clone dos fontes sem checkouts dos motores:

- 90 testes Python passaram.
- 16 testes JavaScript passaram.
- `npm run check` passou.
- `pip check` passou no ambiente Python utilizado.

O teste do clone reutilizou o ambiente Python já instalado e verificado.
Não foi uma instalação integral das dependências em uma máquina nova.
Geração neural, aparência e desempenho exigem avaliação separada na GPU;
os testes automatizados não comprovam fidelidade visual.

## Próximos registros

Manter commits separados para alterações de comportamento, correções e
resultados de experimentos. Documentar parâmetros, ganhos e regressões sem
promover uma variante apenas por gerar mais polígonos. Os dados e imagens
dos experimentos permanecem locais, conforme `.gitignore`; os relatórios
textuais podem ser versionados.
