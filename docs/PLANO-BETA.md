# Forma Local · Preparação para o beta fechado

A meta cobre as fases 1 a 3. O serviço continua local. A abertura para usuários externos pertence à fase 4.

## 1. Consolidação da geração

- [x] Conferir a pintura nas oito vistas após ajustar a geometria por partes quando a projeção regional estiver ativa. Restaurar os vértices anteriores ao ajuste se a pintura ultrapassar os limites.
- [ ] Integrar a reconstrução e articulação por componentes ao fluxo da interface, com validação do GLB em repouso e movimento.
- [ ] Regenerar seletivamente regiões com falhas, limitando tentativas e preservando o controle se nenhuma alternativa passar.
- [ ] Comparar a qualidade do mestre, dos níveis exportados e da pintura no pacote final. Cobrir os casos com e sem rosto e testar regressões no Godot.

### Evidência do controle conjunto de forma e pintura

O comando `.venv\Scripts\python.exe scripts/check_paint_guard.py` usa as referências locais do estudo de projeção adaptativa e os três níveis já texturizados de cada modelo. A conferência valida os arquivos de referência, aplica a mesma rotina da exportação e compara as coordenadas UV e os pixels da textura. Os arquivos de origem permanecem intactos.

| Controle | Principal | LOD 1 | LOD 2 |
|---|---|---|---|
| Gato | Revertido | Aceito | Aceito |
| Capivara | Aceito | Aceito | Revertido |
| Pescador | Revertido | Revertido | Revertido |
| Baú | Sem proposta | Sem proposta | Sem proposta |

O controle mede o aumento do erro absoluto de cor, da fração de contornos desalinhados e do desvio do contraste relativo ao ideal 1. Os limites experimentais por vista são 0,05, 0,006 e 0,01. Na média das oito vistas são 0,01, 0,001 e 0,002. Com nitidez adaptativa, o aumento de erro de cor e gradiente em regiões faciais válidas fica limitado a 0,25 e 0,35. O relatório fica em `lods[].part_geometry.paint_guard` nos metadados. Esses controles são de desenvolvimento e ficam fora da amostra inédita.

## 2. Validação independente

- [ ] Fixar antes da execução um conjunto de 100 pranchas inéditas autorizadas. Reservar 20 para cada categoria de humanos, animais, veículos, objetos e criaturas. Registrar origem, licença, identificador e assinatura de cada arquivo. Excluir variações do mesmo desenho e materiais usados no desenvolvimento.
- [ ] Congelar versão e parâmetros. Registrar falhas de geração no denominador e separar resultados por categoria. Impedir a escolha manual da melhor tentativa.
- [ ] Avaliar cada saída nas oito vistas, registrando aprovação ou reprovação para cada critério abaixo. Conservar as evidências e verificar a abertura do GLB no Godot.
- [ ] Alcançar pelo menos 85 aprovações em 100. Após ajustes orientados pelos resultados, classificar o conjunto como controle de desenvolvimento e usar outra amostra inédita para confirmar generalização.

### Critérios prévios de aceitação

Cada caso precisa passar em todos os critérios aplicáveis. Uma avaliação incompleta permanece pendente e não soma aprovação.

1. GLB carregável, com textura, escala e orientação corretas.
2. Silhueta e proporções reconhecíveis, sem cortes, buracos ou deformações que descaracterizem a referência.
3. Pintura legível, sem duplicação facial ou transferência visível entre peças.
4. Elementos distintivos presentes e posicionados nas vistas correspondentes.
5. Quando o perfil solicitar movimento, articulação coerente e retorno ao repouso sem desprender peças.

## 3. Preparação da plataforma

- [ ] Autenticação e isolamento de projetos, histórico, originais, diagnósticos e downloads. Testar com duas contas e acesso anônimo.
- [ ] Fila com limites por usuário, exclusão mútua da GPU, cancelamento e recuperação após reinício.
- [ ] Monitoramento de falhas, duração e recursos sem registrar imagens ou credenciais.
- [ ] Inventário de licenças de código e pesos, política de privacidade, retenção e exclusão de dados. Registrar pendências antes de distribuir.
- [ ] Instalação simplificada, diagnóstico de requisitos e teste em ambiente limpo.
