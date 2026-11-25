# frontend/

React 18 + Vite + TypeScript. Não usa biblioteca de componentes nem de gráficos: o CSS está em `src/styles.css` e os gráficos são SVG feitos à mão.

```bash
npm install
npm run dev        # http://localhost:5173, com proxy de /api para localhost:8000
npm run build
```

No Docker, o build é servido por nginx em http://localhost:8080, que encaminha `/api` para o container da API com o buffer desligado (necessário para o SSE).

| Arquivo | Conteúdo |
|---|---|
| `App.tsx` | Topo, abas, relógio e o seletor de persona, que faz login de demonstração como visitante, cliente, vendedor ou gestor. |
| `Chat.tsx` | Layout em três colunas. Na esquerda: altímetro, régua e frota. No centro: a conversa com streaming. Na direita: produto e atendimento. A posição na fila atualiza a cada 10 s. |
| `Paineis.tsx` | Dígitos em matriz de pontos, medidor circular, contagem regressiva até o contato do consultor, e os cards de produto, atendimento e frota. |
| `Regua.tsx` | A régua de altura: marca a altura pedida e as barras das máquinas sugeridas. |
| `Artefatos.tsx` | Componentes desenhados a partir do resultado das ferramentas: vitrine, recomendação, orçamento, disponibilidade, comparativo, ficha, encaminhamento, seminovos, ocupação. Clicar na imagem ou no card de um produto pergunta "Me fale sobre o SKU" no chat (via `PerguntarCtx`). |
| `Markdown.tsx` | Renderizador mínimo, sem `innerHTML`. Trata negrito, listas e as citações `[n]`. |
| `Painel.tsx` | Painel comercial: KPIs, receita, ocupação, fila e equipe, ranking, qualidade e saúde do agente. |
| `api.ts` | Cliente HTTP, leitor de SSE e formatadores. |

O visual é escuro de propósito: painéis de vidro (`backdrop-filter`) sobre a cena da obra em `public/cenario/obra.svg`. As cores ficam em variáveis no topo do CSS. Para regenerar a cena:

```bash
python frontend/scripts/gerar_cenario.py
```

As ilustrações dos equipamentos estão em `public/produtos/<categoria>.svg`. Se o modelo tiver `imagem_url` no banco, a foto real é usada no lugar.
