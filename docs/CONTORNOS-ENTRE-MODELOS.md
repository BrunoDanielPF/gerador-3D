# Alinhamento de contornos entre modelos

Rodada de 11/12/2026. Implementado um ensaio de registro 3D limitado, aplicado com o mesmo algoritmo às cabeças de personagens, ao baú inteiro e à hipótese circular do estepe. O ajuste conjunto do baú passou na triagem dos dois ângulos reservados. Os personagens e o estepe ainda não justificam aplicação global. **Nenhum GLB principal ou textura foi alterado.**

## O que as imagens mostram

As imagens abaixo são referências com os contornos projetados de pontos 3D sobrepostos: vermelho é o controle; verde é a hipótese ajustada. **Não são renders de um novo modelo texturizado nem imagens geradas para simular progresso.** A mesma transformação conjunta produz os dois contornos verdes, sem ajustar cada imagem reservada separadamente.

![Baú: projeções antes e depois do ajuste conjunto](images/component-contours/chest.webp)

![Capivara: ganho desigual entre os lados](images/component-contours/capy.webp)

![Pescador: ganho ainda insuficiente em uma das vistas](images/component-contours/fisher.webp)

## Método e critérios

Uma translação 3D e uma escala uniforme são estimadas comparando os envelopes convexos projetados com máscaras existentes. A translação fica limitada a 4% da maior dimensão do componente e a escala a 0,94–1,06. Não há rotação livre, deformação facial ou alteração das câmeras durante a otimização. Uma penalidade favorece ajustes menores; se a busca piora o treinamento, a identidade é mantida.

Primeiro são feitas duas divisões: frente/lateral esquerda com três quartos esquerdo reservado, e frente/lateral direita com três quartos direito reservado. Depois, o ensaio conjunto usa frente e ambas as laterais, reservando **os dois três quartos**. Esse ensaio conjunto orienta a comparação principal; um lado favorável isolado não basta.

O otimizador recebe somente as máscaras de treinamento. As máscaras reservadas são lidas para medir o resultado depois de escolher os parâmetros. As câmeras de referência são congeladas antes desse ajuste; as oblíquas são calibradas sobre a malha de controle e a silhueta completa da referência. Logo, os ângulos são reservados do **ajuste local**, não de toda a preparação dos dados.

A triagem exige, em cada ângulo reservado, redução de pelo menos 5% e 0,5 pixel no erro simétrico de contorno; nenhuma vista medida pode piorar esse erro ou perder mais de 0,002 de IoU. A solução precisa ficar dentro dos limites, com otimização concluída. As medidas usam máscaras de 256 px, convertidas para unidades equivalentes à referência de 512 px.

## Resultados do ajuste conjunto

| Caso/componente | Erro esquerdo: antes → depois | Erro direito: antes → depois | Decisão |
| --- | --- | --- | --- |
| Capivara: cabeça | 8,43 → 8,25 px (−2,1%) | 8,31 → 6,95 px (−16,3%) | Recusado: ganho esquerdo insuficiente |
| Pescador: cabeça | 8,81 → 8,55 px (−3,0%) | 8,88 → 7,76 px (−12,5%) | Recusado: ganho esquerdo insuficiente |
| Baú: volume completo | 5,35 → 3,70 px (−30,9%) | 5,28 → 3,98 px (−24,7%) | Passou na triagem de contorno; hipótese para revisão |
| Gato: cabeça | Não ajustado | Não ajustado | Detecção de identidade ambígua |

No gato, a caixa escolhida como cabeça ocupa aproximadamente 104% da área retangular do objeto visível: o detector está incluindo o conjunto/veículo. Uma caixa menor existe com confiança abaixo do limite atual, que não foi reduzido para fazê-la passar. O teste se abstém antes de mover uma região cuja identidade não está confirmada.

Os ajustes separados também expõem o risco de escolher só o melhor lado: na capivara, o treino frente/direita melhora o contorno reservado em 19,5%; o treino frente/esquerda piora seu reservado em 7,2%. No baú, ambos os ensaios separados passam, além do conjunto. Assim, o ganho medido nesta rodada não se restringe à capivara.

O estepe usa suas máscaras traseiras e a hipótese circular previamente ajustada, **não faces do estepe identificadas na malha neural**. Treinamento com traseira/esquerda reduz o erro reservado direito de 6,75 para 5,57 px (−17,5%); a divisão inversa piora o esquerdo de 3,02 para 3,24 px (+7,0%). Não há correção bilateral aprovada para aplicar à pintura.

## Limites e o olho aparentemente duplicado

O envelope convexo mede encaixe externo aproximado. Não reconhece olhos, focinho, anatomia, materiais ou detalhes internos; também não recupera concavidades nem comprova profundidade. Translação/escala podem compensar parte de um erro de câmera ou proporção, sem provar qual dos dois causou o desvio. Não foi exportado um GLB modificado a partir desses pontos.

A possível duplicação do olho permanece pendente e deve continuar separada dessa triagem. No controle congelado da capivara, a avaliação anterior registra mais componentes escuros que a referência nos dois três quartos: 3 contra 1 à esquerda e 2 contra 1 à direita. Isso **não conta olhos semanticamente**; sombras, boca e bordas podem produzir falsos positivos. Não tratamos a aparência de “apenas um olho duplicado” como uma contagem confirmada nem apagamos marcas com base apenas nessa heurística. Nenhuma pintura facial foi modificada nesta rodada.

Os quatro modelos são casos conhecidos de desenvolvimento. O baú testa uma classe geométrica diferente e o pescador evita limitar o ensaio a animais sobre veículos, mas isso não demonstra generalização para uma imagem inédita. O importador continua com seu contrato atual de prancha 4×2; não foi adicionado reconhecimento de qualquer disposição de vistas.

## Próximos passos

1. Para o baú, conferir contornos completos, pontos internos e alinhamento da textura antes de converter a hipótese em uma revisão 3D. Passar no envelope não basta para promover o resultado.
2. Para personagens, melhorar a identidade da cabeça e usar correspondências internas de focinho/olhos em várias vistas. Exigir abstenção em rosto do veículo, olhos abertos, barba ou observações ambíguas.
3. Para estepe/carroceria, medir as duas bordas separadamente na superfície visível da malha. Se um ajuste melhora um lado e piora o outro, revisar a forma/câmera; não ampliar a mistura de pintura para esconder o desvio.
4. Repetir comparações em outros casos e manter uma futura imagem inédita fora da escolha de parâmetros. Documentar também recusas, sem apresentar ganho local como melhora global.

## Reprodução

```powershell
./.venv/Scripts/python.exe scripts/benchmark_component_contours.py --output data/experiments/NOVOS-CONTORNOS
./.venv/Scripts/python.exe -m pytest tests/test_component_contours.py -q
```

Exige controles e máscaras locais anteriores. O script usa dados congelados e não executa nova inferência neural. Os tempos por caso no ensaio conjunto completo, incluindo calibração e três ajustes, foram aproximadamente 19 s para capivara, 16 s para pescador e 27 s para baú. Não foi medido um novo pico de VRAM.

Validação: **215 testes Python**, incluindo oito novos testes de projeção, limites, abstenção, preservação dos pontos e independência das máscaras reservadas. Os 30 testes JavaScript da rodada anterior permanecem como última validação da interface, sem alterações nesta rodada. [Resultados completos compactados](experimentos/component-contours-2026-12-11.json); procedência em `images/component-contours/sources.json`. Artefatos locais em `data/experiments/component-contours-v1` e `v2`.
