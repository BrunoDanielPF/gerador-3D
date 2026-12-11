# Diagnóstico regional e consistência entre vistas

Rodada E02/E04 de 11/12/2026. Foram executadas seis deformações regionais nos três personagens, com o baú como controle sem rosto, e uma auditoria de correspondências independente da malha e da pintura. Nenhuma candidata foi promovida. O resultado identifica uma restrição anterior ao refinamento: parte das correspondências assistidas não é compatível com as câmeras atuais, mesmo considerando a incerteza declarada das marcações.

## Separação das etapas

As comparações usam o mesmo recorte de referência em quatro colunas: imagem original, mestre denso cinza, LOD 0 cinza e o mesmo LOD 0 com sua pintura existente. As duas últimas colunas isolam a aparência sobre uma geometria compartilhada; a primeira comparação cinza também evidencia a mudança de malha entre mestre e LOD. Não houve nova pintura ou reconstrução neural nesta rodada.

![Pescador: referência, mestre denso, LOD 0 cinza e o mesmo LOD com pintura](images/regional-rays/fisher-stages.webp)

O mestre já apresenta diferenças de focinho e relevo facial. O LOD perde relevo adicional, enquanto a cor recupera marcas visuais e também evidencia desalinhamentos. Um olho pintado e um detalhe geométrico não são a mesma evidência; as imagens não constituem uma contagem automática validada de olhos duplicados.

Controles adicionais: [gato](images/regional-rays/cat-stages.webp), [capivara](images/regional-rays/capy-stages.webp) e [baú](images/regional-rays/chest-stages.webp). Os recortes de cabeça usam máscaras previamente aceitas, que permanecem hipóteses de região.

## Sondagens da superfície e deformação regional

As marcações assistidas de olhos, ponta do nariz e narinas localizam sondagens sobre a superfície frontal. Uma sondagem é o vértice próximo à interseção do raio da marcação com a malha; não é reconhecimento automático do relevo de um olho ou nariz. O desvio frontal dessa amostragem foi medido e ficou abaixo de um pixel nos casos executados.

Para cada sondagem, ajusta-se somente sua profundidade ao longo do raio frontal, utilizando as observações laterais correspondentes. O ajuste é limitado a 10% da extensão da cabeça. Uma interpolação escalar regional transfere esses deslocamentos à superfície, com intensidades de 25%/50%, deslocamento final máximo de 2,5% da extensão da cabeça e transição suave no pescoço. O exterior da região permanece exatamente fixo. A projeção frontal dos vértices é preservada.

As oblíquas não ajustam profundidade, controles ou intensidades. A avaliação compara as sondagens transferidas com as marcações reservadas, o contorno global e a janela da cabeça. O critério exige consistência de treinamento, redução mediana reservada de pelo menos 20%, erro final de até 6 px por observação, estabilidade dos contornos e integridade da superfície. Ele ainda não certificaria identidade anatômica ou visibilidade dos detalhes reais.

| Personagem | Mediana reservada inicial | Variante 25% | Resultado |
| --- | ---: | ---: | --- |
| Pescador | 8,426 px | 8,525 px | Piora; nariz sem consistência suficiente no treinamento |
| Gato | 13,976 px | 11,129 px | Sondagens aproximadas, mas erro final alto e contorno local pior |
| Capivara | 12,870 px | 11,642 px | Erro alto, ajustes no limite e contorno local pior |
| Baú | Sem observações faciais | Sem deformação | Controle preservado |

A capivara em 50% também apresentou um triângulo invertido e foi recusada por esse motivo. As seis variantes preservaram o exterior e a projeção frontal; isso foi insuficiente para aprovar uma correção facial. Interseções não foram certificadas.

![Gato: referência, mestre e duas deformações regionais recusadas](images/regional-rays/cat-comparison.webp)

Outras comparações: [pescador](images/regional-rays/fisher-comparison.webp) e [capivara](images/regional-rays/capy-comparison.webp).

## Auditoria epipolar: verificar o par antes de deformar

Com duas câmeras fixas, uma marcação frontal define uma linha de posições possíveis na segunda imagem. Um ponto que permanece na mesma posição frontal deve projetar-se nessa linha, qualquer que seja sua profundidade. A distância da marcação lateral à linha mede uma inconsistência que não depende da malha ou da textura.

A auditoria utiliza as coordenadas anotadas diretamente, sem sondagens de superfície. A incerteza de ±2 px em ambos os eixos das duas marcações forma duas caixas. A restrição epipolar é avaliada nos 16 pares de cantos: seus extremos nessas caixas ocorrem nos cantos. Um intervalo com sinal constante indica que nem essas margens admitem uma correspondência geométrica. O relatório inclui um limite inferior conservador do desvio restante.

| Personagem | Pares laterais conflitantes | Distância nominal mediana | Pares oblíquos conflitantes |
| --- | ---: | ---: | ---: |
| Pescador | 0/4 | 2,893 px | 3/6 |
| Gato | 4/4 | 6,973 px | 1/6 |
| Capivara | 4/4 | 13,345 px | 6/6 |
| Baú | 0 observações | Não aplicável | 0 observações |

![Gato: linhas epipolares e marcações laterais com conflito sob as câmeras atuais](images/regional-rays/cat-epipolar.webp)

Outros diagnósticos: [pescador](images/regional-rays/fisher-epipolar.webp) e [capivara](images/regional-rays/capy-epipolar.webp).

**A conclusão é condicional às câmeras e às identidades anotadas.** As marcações foram assistidas por inspeção visual, sem confirmação independente. O conflito pode resultar de câmera inadequada, associação incorreta de identidade ou diferenças entre os desenhos. A auditoria não atribui a causa a uma dessas possibilidades e não declara a prancha inválida. A ausência de conflito também não comprova que o ponto esteja visível ou na superfície correta. As câmeras foram preparadas anteriormente sobre referências conhecidas; a avaliação não é um caso novo independente.

## Decisão e sequência de pesquisa

Nenhuma deformação ou pintura foi aplicada à geração padrão. A auditoria epipolar passa a ser uma ferramenta de pesquisa para impedir que correspondências incompatíveis sejam tratadas como alvos confiáveis de escultura. A etapa seguinte deve revisar a consistência dos conjuntos câmera/identidade antes de novas deformações guiadas por esses pontos, medindo a compatibilidade dos pares e a visibilidade sobre a superfície.

Como o ajuste conjunto de poses anterior também não passou nos critérios, ampliar seus graus de liberdade não constitui uma solução validada. Uma nova hipótese precisa explicitar qual observação ou prior independente resolve a ambiguidade. E03 permanece separado: a aparência deverá ser avaliada sobre uma geometria congelada, sem usar melhoria de textura para declarar correção do volume. O ensaio com objeto novo, E05, continua pendente.

## Reprodução e validação

- [Campo regional](../app/regional_ray_field.py), [experimento regional](../scripts/experiment_regional_rays.py), [auditoria epipolar](../app/epipolar_audit.py) e [execução da auditoria](../scripts/audit_epipolar_regions.py).
- [Medidas regionais](experimentos/regional-rays-regional-2026-12-11.json), [pares e limites epipolares](experimentos/regional-rays-epipolar-2026-12-11.json), [publicação das imagens](../scripts/publish_regional_rays.py) e [fontes/hashes](images/regional-rays/sources.json).
- 319 testes Python e 32 JavaScript aprovados, além de verificação sintática JavaScript. Os testes incluem recuperação sintética de profundidade, invariância frontal, exterior preservado e correspondências 3D válidas com perturbações de até ±1,9 px sob câmeras oblíquas.
- Os arquivos originais dos quatro controles permaneceram inalterados por hash. Não houve teste adicional em Godot, validação de animação ou detector universal de detalhes faciais.
