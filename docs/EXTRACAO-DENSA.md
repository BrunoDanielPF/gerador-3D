# Reconstrução antes da otimização

## Controle de resolução — 9 de dezembro de 2026

O teste usa os quatro recortes preparados do gato do trabalho
`70563453-41f7-4c18-99b0-1822614d8890`, sem refazer a remoção de fundo,
alterar câmeras ou aplicar correção de rodas/cabeça. Os hashes das entradas
ficam no relatório. O caso já orientou ajustes e é um controle de
desenvolvimento, não uma amostra inédita.

| Medida | Turbo 256 anterior | Turbo 384 novo |
| --- | ---: | ---: |
| Passos / semente | 8 / 12345 | 8 / 12345 |
| Faces depois da mesma limpeza | 490.578 | 1.103.168 |
| Tempo interno de geração e extração | 100,1 s | 221,2 s |
| Pico de memória alocada pelo PyTorch | 2.514 MiB | 2.514 MiB |

O novo ensaio levou 265,8 s incluindo importações e exportações. O pico
PyTorch não inclui a memória do contexto gráfico, outros processos ou
toda a memória reservada pelo driver; não é o uso total exibido pelo
`nvidia-smi`. A malha limpa permaneceu fechada e orientada. A limpeza
removeu 2.346 dos 1.105.514 triângulos brutos; ambos os GLBs foram guardados.

As renderizações usam a transformação do controle nos dois modelos,
câmeras e luz idênticas, sem pintura ou redução. A concordância entre as
silhuetas ficou em 99,56% na frente 3/4 e 99,67% na traseira 3/4. Isso mede
mudança em relação ao controle, não fidelidade a um modelo 3D verdadeiro.
O aumento de densidade trouxe pouca alteração visual: as formas fundidas,
a leitura dos acessórios e as limitações da traseira persistem. Não há
justificativa para promover 384 como solução de qualidade por si só.

Evidências: `data/experiments/dense-extraction-v1/cat-384/benchmark.json`,
`comparison.json`, `comparison-mobile.jpg`, `dense.glb`, `raw.glb`.

## Comparação do modelo base

O gerador mantém Turbo como padrão. Um argumento interno explícito
`multiview_variant='standard'` permite o ensaio separado com os pesos
`hunyuan3d-dit-v2-mv`, fixados na mesma revisão
`3a761b539b29fe4ff64714813aa9560fd66f5de0`. Não é o Turbo com mais passos.
O exemplo oficial usa Standard com 30 passos:
https://huggingface.co/tencent/Hunyuan3D-2mv.

O ensaio Standard usa 384, as mesmas quatro imagens e semente, sem pintura
ou redução. Compará-lo ao Turbo 384 permite manter a extração constante;
os pesos e os passos mudam juntos como perfil de inferência. Ganho ainda
precisa ser verificado no resultado, não inferido do nome do perfil.

### Resultado Standard

O ensaio `cat-standard-384-retry` terminou na RTX 3050 de 6 GB, com
1.122.480 faces depois da limpeza, malha fechada e orientação consistente.
O pico alocado pelo PyTorch foi de 2.893 MiB. Os 431,1 s totais incluem o
primeiro download de aproximadamente 4,93 GB de pesos; os 421,6 s internos
também incluem esse download, portanto não devem ser apresentados como
comparação de velocidade com o Turbo em cache.

Na inspeção com as mesmas câmeras e iluminação, o Standard produziu
bigodes mais contínuos, maior separação das patas dianteiras do gato e
um sino lateral mais legível. A silhueta também mudou, incluindo as
proporções da cabeça; não se trata apenas de adicionar triângulos. A cauda
continua espessa/fundida à traseira, e a qualidade não foi equiparada ao
exemplo do Meshy. A concordância de silhueta com o Turbo 384 foi de 95,79%
na frente e 96,27% atrás; esses números não são notas de qualidade.

O candidato não foi promovido ao padrão. Faltam a repetição com os outros
personagens, a conferência das proporções em todas as vistas e a avaliação
da pintura, que não foi aplicada neste ensaio. A comparação e as malhas
estão em `data/experiments/dense-extraction-v1/cat-standard-384-retry`.

A primeira tentativa, `cat-standard-384`, foi interrompida porque o
download não transferia bytes. A tentativa seguinte usou a mesma revisão
oficial com a URL pública de download atualizada na sessão HTTP, sem
alterar os pesos ou instalar dependências. A primeira tentativa foi
preservada como interrompida; não é uma falha de reconstrução 3D.

Comandos reproduzíveis:

```powershell
.\.venv\Scripts\python.exe scripts/benchmark_dense_multiview.py data/models/70563453-41f7-4c18-99b0-1822614d8890 data/experiments/dense-extraction-v1/nova-pasta --resolution 384 --variant standard
.\.venv\Scripts\python.exe scripts/compare_dense_extraction.py data/experiments/dense-extraction-v1/cat-384 data/experiments/dense-extraction-v1/nova-pasta
```

Cada execução exige uma pasta nova e guarda falhas, hashes, parâmetros,
tempos, malha bruta e malha limpa. Os arquivos NPZ seguem Z-up como os
controles existentes; os GLBs seguem Y-up.

## Acompanhamento real

O decoder agora informa o número de consultas volumétricas já concluídas,
em intervalos de aproximadamente 5%. O contador não muda as consultas ou
seus resultados e só avança depois de uma chamada bem-sucedida. Ao final,
avisa separadamente que a superfície está sendo convertida em triângulos.
Esse percentual pertence à extração do campo, não à qualidade nem ao
processo inteiro. As próximas gerações recebem as mensagens no diário
de etapas existente; o primeiro ensaio 384 antecedeu essa instrumentação.

O comparador no navegador também oferece “Volume original · antes da
redução” quando há `model-high.glb`. A escolha preserva o ângulo e o modelo
final continua sendo a opção inicial. O aviso distingue a reconstrução
dos refinamentos e da pintura final, e informa o maior peso do arquivo.
A abertura foi verificada no navegador com o gato, com captura em
`cat-384/browser-comparison.jpg`. Verificação do código: 89 testes Python
e 16 JavaScript passaram.

## Critério para continuar

Promover um perfil exige melhoria visível de elementos, separação e
profundidade, com memória/tempo aceitáveis. Antes de ativá-lo por padrão,
repetir a avaliação com pescador e capivara. Depois, transferir o relevo
real do mestre para os LODs por mapas de normais e validar na engine.
Mais resolução não recupera detalhe ausente do campo previsto, e mapas
de normais não recuperam uma silhueta ou peça ausente do mestre.
