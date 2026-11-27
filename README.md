# Chamados de TI

Sistema local para o técnico de informática de uma prefeitura registrar e acompanhar chamados, equipamentos e visitas técnicas. Adaptado do app de denúncias ambientais.

## Como iniciar

**Windows (jeito rápido):** dê dois cliques em `iniciar_chamados.bat`.
Na primeira vez ele instala o Flask (precisa de internet) e depois abre o sistema no navegador em `http://127.0.0.1:5000`. Deixe a janela preta aberta enquanto estiver usando.

**Manualmente (qualquer sistema):**

```
pip install flask
python app_chamados.py
```

Requisitos: Python 3.8 ou superior. O Python deve ser instalado com a opção "Add Python to PATH" marcada.

## Arquivos

| Arquivo | Para que serve |
|---|---|
| `app_chamados.py` | O sistema inteiro |
| `iniciar_chamados.bat` | Atalho para iniciar no Windows |
| `chamados.db` | Banco de dados (criado automaticamente na primeira execução) |
| `uploads/` | Prints e documentos anexados (criada automaticamente) |

Mantenha todos na mesma pasta.

## Como usar

1. **Novo chamado:** informe categoria, prioridade, solicitante, telefone ou ramal, setor ou unidade e a descrição. O equipamento é opcional. O prazo é calculado pela prioridade, mas você pode escolher outro.
2. **Atualizar chamado:** na tela do chamado, registre o que foi feito, o tempo gasto, mude o status ou a prioridade e anexe prints.
3. **Visitas técnicas:** agende a visita no chamado (data e hora). Ela aparece na aba **Agenda** e no contador da tela inicial. Ao concluir, marque como realizada e descreva o que foi feito.
4. **Equipamentos:** cadastre computadores, impressoras, roteadores etc. com patrimônio, modelo, série e local. Cada equipamento mostra o histórico de chamados e tem o botão para abrir um novo chamado.
5. **Locais e categorias:** adicione as unidades da sua prefeitura (escolas, UBS, secretarias) e categorias próprias.
6. **Relatório:** escolha o período para ver chamados abertos e resolvidos, tempo médio de resolução, horas de atendimento e os maiores problemas. O botão **Exportar CSV** gera uma planilha que abre no Excel.

A lista inicial mostra só os chamados em aberto, com os mais urgentes primeiro. Para ver os resolvidos, mude o filtro de status para "Todos" ou "Resolvido".

### Status dos chamados

Aberto, Em atendimento, Aguardando peça/terceiro, Aguardando solicitante, Resolvido.

### Prazos padrão por prioridade

| Prioridade | Prazo |
|---|---|
| Urgente | 1 dia |
| Alta | 2 dias |
| Normal | 5 dias |
| Baixa | 10 dias |

## Personalização

No começo do arquivo `app_chamados.py`:

- `ORGAO`: nome do município, exibido no topo do sistema.
- `PRAZOS`: prazo em dias de cada prioridade.
- `STATUS`, `TIPOS`, `EQ_TIPOS`: listas de status, tipos de atualização e tipos de equipamento.

Categorias e locais se editam direto no sistema, nas abas **Categorias** e **Locais**.

## Backup

- Pelo sistema: use o link **Baixar cópia do banco de dados** no rodapé.
- Manualmente: copie `chamados.db` **e** a pasta `uploads/` para um pendrive ou outro computador.

Faça backup com frequência. Para restaurar, coloque os dois de volta na pasta do sistema.

## Segurança

O sistema roda somente neste computador (`127.0.0.1`) e **não tem login**. Não o exponha na rede da prefeitura sem antes adicionar autenticação. Não registre senhas de usuários ou equipamentos nos campos de texto.

## Problemas comuns

- **"Python não encontrado":** instale o Python e marque "Add Python to PATH".
- **Porta 5000 em uso:** feche outras instâncias do sistema ou altere `port=5000` no final do `app_chamados.py`, e use o novo endereço no navegador.
- **Erro ao instalar o Flask:** verifique a internet. Depois rode `pip install flask` manualmente.
