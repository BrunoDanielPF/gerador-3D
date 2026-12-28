# Estúdio privado 3D

Modo experimental para uma instalação local de testes em Windows. O processo atende somente em [127.0.0.1 na porta 8766](http://127.0.0.1:8766). A biblioteca individual da porta 8765 permanece separada. Não publicar essas portas, usar proxy ou criar túnel. Não há operação pública ou isolamento entre administradores da mesma máquina.

## Instalação e acesso

Com Python, Git, drivers NVIDIA compatíveis e PowerShell, executar na pasta do projeto. Para uma instalação existente, começar pelo diagnóstico.

```powershell
.\estudio-privado.ps1 -Instalar
.\estudio-privado.ps1 -Diagnostico
.\estudio-privado.ps1 -CriarConta artista
.\estudio-privado.ps1
```

O instalador chama os dois instaladores do projeto, que instalam dependências e obtêm código de terceiros. O diagnóstico verifica presença de módulos, arquivos dos motores, CUDA e espaço livre. A primeira geração pode exigir downloads adicionais dos pesos. O teste de instalação em ambiente limpo continua pendente.

Cada conta recebe uma chave aleatória exibida no terminal durante a criação. Guardar a chave em local privado. A entrada no navegador cria uma sessão de oito horas. Sair invalida a sessão. A chave continua válida. O piloto ainda exige procedimentos de revogação e recuperação de conta antes de qualquer oferta externa. Usar uma conta e perfil de navegador próprios. A chave e o cookie dão acesso ao conteúdo da conta.

## Dados e retenção

- O modo privado usa `data/private`, excluído do Git. A base SQLite contém nomes de contas, resumos das chaves e sessões, nomes dos projetos, estado e duração das gerações, categoria de falha e pico de memória quando disponível.
- Cada importação cria um projeto. Gerações sobre a mesma imagem formam o histórico. Originais processados, referências, diagnósticos, parâmetros e arquivos para Godot ficam na máquina até exclusão. Não existe expiração automática dos projetos.
- Em **Projetos**, expandir **Excluir projeto** e confirmar. Uma tarefa ativa precisa ser cancelada primeiro. A exclusão remove o arquivo da imagem, as pastas das gerações e os registros do projeto. Downloads, backups e cópias de sincronização do sistema ficam fora dessa operação. Verificar a configuração do OneDrive quando a instalação estiver em uma pasta sincronizada.
- O acesso a arquivos do sistema operacional é independente das contas do aplicativo. Os arquivos em disco não são cifrados pelo estúdio. A proteção das rotas web não protege contra acesso direto à pasta de dados.
- O painel técnico em `/api/metrics` agrega apenas as tarefas da conta, sem imagens, nomes de arquivos ou chaves. Os dados somem ao excluir os projetos. Os instaladores e bibliotecas podem contatar os repositórios dos modelos. A aplicação não envia a imagem para uma API externa de reconstrução.

## Fila

Uma instalação executa uma geração privada por vez. A fila admite até duas tarefas ativas por conta e oito no total. O bloqueio da GPU é compartilhado com os processos de reconstrução 3D do aplicativo local. Após reinício, tarefas em espera continuam na fila. Uma tarefa interrompida fica registrada como falha e um cancelamento pendente termina como cancelado. Um encerramento abrupto do sistema ainda exige conferir processos órfãos. A fila só publica o estado de sucesso depois de verificar o pacote exportado.

## Limites de distribuição

O [inventário de terceiros](../THIRD_PARTY_NOTICES.md) documenta os principais componentes. A revisão completa das dependências indiretas, das licenças dos pesos, dos termos de distribuição e dos direitos sobre as imagens permanece pendente. A interface autenticada cobre a reconstrução 3D. O gerador de sprites e a biblioteca legada ficam fora desse modo.
