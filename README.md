# Atomic SQLite Backup & Retention Orchestrator

![Interface Atomic SQLite Backup Orchestrator](docs/preview.png)

Orquestrador + **Console Web (`--serve`)** em Python para backups diários seguros de servidores Linux/VPS: realiza **snapshot atômico a quente de bancos SQLite (`sqlite3.backup`)** — evitando corrupção mesmo com escrita ativa em modo WAL — empacota configurações em `.tar.gz`, gera manifesto com checksum **SHA-256** e aplica **política automática de retenção**.

## Recursos

- **Backup Atômico SQLite (Hot Snapshot):** usa a API nativa `sqlite3.Connection.backup()` em vez de `cp`, garantindo consistência transacional mesmo sob carga.
- **Integridade Verificável:** grava arquivo `.sha256` ao lado de cada pacote `.tar.gz` gerado.
- **Rotação Automática:** mantém somente os `keep_last` backups mais recentes, impedindo que o disco da VPS lote.
- **Zero Dependências Externas:** 100% Python padrão, fácil de agendar via `cron` ou `systemd timer`.

## Como Executar

```bash
python -m src.cli --serve   # Abre o Console Web em http://127.0.0.1:8025
python -m src.cli --demo    # Executa via CLI
pytest -v
```
