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

O instalador chama os dois instaladores do projeto, que instalam dependências e obtêm código de terceiros. O diagnóstico verifica presença de módulos, arquivos dos motores, CUDA e espaço livre. A primeira geração pode exigir downloads adicionais dos pesos. A validação usou uma pasta temporária, Python 3.12.8 e um ambiente virtual novo no Windows, sem acesso aos pacotes de usuário. Foram reutilizados o cache de downloads e o driver NVIDIA do computador. O instalador obteve TripoSR e Hunyuan nos commits previstos e o diagnóstico reconheceu CUDA. A verificação de dependências passou. Os sete testes do estúdio e uma conexão HTTP em loopback confirmaram autenticação, bloqueio anônimo, carregamento do visualizador e disponibilidade dos motores. A sessão foi encerrada e o servidor de teste desligado. O ensaio não incluiu uma nova inferência com cache de pesos vazio ou uma instalação em outro computador.

Cada conta recebe uma chave aleatória exibida no terminal durante a criação. Guardar a chave em local privado. A entrada no navegador cria uma sessão de oito horas. Sair invalida a sessão. A chave continua válida. O piloto ainda exige procedimentos de revogação e recuperação de conta antes de qualquer oferta externa. Usar uma conta e perfil de navegador próprios. A chave e o cookie dão acesso ao conteúdo da conta.

## Dados e retenção

As sessões expiram após oito horas. O login remove registros de sessões expiradas. **Sair** revoga a sessão atual. Em **Projetos → Excluir minha conta**, a chave da própria conta confirma a remoção do cadastro e de todas as sessões. É necessário excluir os projetos primeiro. A operação não garante apagamento forense de arquivos, páginas do SQLite, cópias externas ou dados já abertos em outros navegadores.

- O modo privado usa `data/private`, excluído do Git. A base SQLite contém nomes de contas, resumos das chaves e sessões, nomes dos projetos, estado e duração das gerações, categoria de falha e pico de memória quando disponível.
- Cada importação cria um projeto. Gerações sobre a mesma imagem formam o histórico. Originais processados, referências, diagnósticos, parâmetros e arquivos para Godot ficam na máquina até exclusão. Não existe expiração automática dos projetos.
- Em **Projetos**, expandir **Excluir projeto** e confirmar. Uma tarefa ativa precisa ser cancelada primeiro. A exclusão remove o arquivo da imagem, as pastas das gerações e os registros do projeto. Downloads, backups e cópias de sincronização do sistema ficam fora dessa operação. Verificar a configuração do OneDrive quando a instalação estiver em uma pasta sincronizada.
- O acesso a arquivos do sistema operacional é independente das contas do aplicativo. Os arquivos em disco não são cifrados pelo estúdio. A proteção das rotas web não protege contra acesso direto à pasta de dados.
- O painel técnico em `/api/metrics` agrega apenas as tarefas da conta, sem imagens, nomes de arquivos ou chaves. Os dados somem ao excluir os projetos. Os instaladores e bibliotecas podem contatar os repositórios dos modelos. A aplicação não envia a imagem para uma API externa de reconstrução.

## Fila

Uma instalação executa uma geração privada por vez. A fila admite até duas tarefas ativas por conta e oito no total. O bloqueio da GPU é compartilhado com os processos de reconstrução 3D do aplicativo local. Após reinício, tarefas em espera continuam na fila. Uma tarefa interrompida fica registrada como falha e um cancelamento pendente termina como cancelado. Um encerramento abrupto do sistema ainda exige conferir processos órfãos. A fila só publica o estado de sucesso depois de verificar o pacote exportado.

## Limites de distribuição

O [inventário de terceiros](../THIRD_PARTY_NOTICES.md) registra os componentes, as revisões dos pesos e as pendências de distribuição. A interface autenticada cobre a reconstrução 3D. O gerador de sprites e a biblioteca legada ficam fora desse modo.

## Movimento de cabeça em pose T

A segunda análise é automática no estúdio privado para pranchas multivista com animação solicitada, pacote estático válido e sem clipe aceito. O detector localiza a cabeça em pelo menos três vistas, incluindo a frente e um perfil. Confere se as duas pernas ficam em lados opostos, se os braços estendidos são mais largos que a cintura e se a superfície tem uma seção estreita entre os ombros e a cabeça. A regra dispensa chapéu.

O corte é calculado uma vez e o pivô é reutilizado nos três níveis. A exportação ocorre em uma pasta temporária, com verificação dos pacotes antes e depois da substituição. Uma detecção inconclusiva preserva o resultado estático. A intervenção limita-se a girar a cabeça e não anima os braços ou as pernas.

![Dois modelos com giro de cabeça, de frente e em diagonal](images/beta-pescoco.gif)

O GIF reúne 24 instantes dos clipes exportados, capturados no Godot. As faixas no cabelo e nos ombros pertencem à pintura original. Duas cópias de gerações de humanos em pose T receberam o clipe. A conferência do Godot em 33 instantes por nível verificou os pivôs e o retorno ao repouso nos seis GLBs. A checagem da detecção também excluiu a vaca, o cavalo, o carro, a cama e a criatura. A amostra original da validação permanece inalterada.
