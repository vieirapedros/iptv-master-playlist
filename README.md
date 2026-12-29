# IPTV Master Playlist

<!-- PLAYLIST-STATS:START -->
## Última atualização

- Atualizada em: 29/12/2026 às 16:40 (Brasília)
- Entradas totais: 13715
- Aprovadas em teste de mídia (23 países): 2752
- Publicadas com filtro HTTP, sem teste de mídia (WORLD e IPTV-ORG): 10963
- URLs em quarentena: 15428
- URLs descartadas: 6224

Contagens de URLs, não emissoras. Mídia: amostra de 20 segundos; HTTP mantém cache e exceções do script. Política em VALIDATION.md.
<!-- PLAYLIST-STATS:END -->

<!-- EPG-STATS:START -->
## Guia de programação (EPG)

- Endereço: https://vieirapedros.github.io/iptv-master-playlist/epg.xml
- Entradas da playlist com guia: 555 de 13715 (4.0%)
- Entradas sem tvg-id: 3049
- Canais no guia: 540 | Programas: 28900
- Fontes lidas: 26 de 27

Cobertura medida por tvg-id; canais sem identificador correspondente ficam sem programação.
<!-- EPG-STATS:END -->


Pipeline que consolida dezenas de fontes públicas de listas IPTV (`.m3u`) em uma única
playlist validada e organizada por país.

## URL da playlist (aponte o player para cá)

```
https://raw.githubusercontent.com/vieirapedros/iptv-master-playlist/main/master.m3u
```

## Fontes e créditos

- **Apsattv** — listas de LG Channels, Samsung TV Plus, Rakuten TV, Movie Ark BR e outras plataformas.
  Fonte: https://www.apsattv.com/streams.html. As listas são de uso pessoal e gratuito;
  o autor não permite o uso em nenhum serviço pago.
- **Free-TV/IPTV** — listas por país (https://github.com/Free-TV/IPTV).
- **LITUATUI/M3UPT** — canais de Portugal (https://github.com/LITUATUI/M3UPT).
- **xN1ckuz/OpenIPTVItaly** — canais da Itália (https://github.com/xN1ckuz/OpenIPTVItaly).
- **doms9/iptv** — canais e eventos (https://github.com/doms9/iptv).
- **BuddyChewChew, iprtl, abusaeeidx, appcml** — agregadores de plataformas FAST (Pluto, Plex, Roku, Samsung, Tubi, Xumo).
- **iptv-org/iptv** — fonte local `playlist_iptv-org.m3u`.

A lista completa de URLs está no array `URLS` de `update_playlist.sh`.

## Como funciona

1. **Download** — busca todas as fontes em `update_playlist.sh` (`URLS`) mais as
   fontes locais versionadas em `LOCAL_SOURCES` (ex.: `playlist_iptv-org.m3u`).
   Falhas de download são registradas no log, sem derrubar o pipeline.
2. **Parse** — extrai `#EXTINF` + URL + `#EXTVLCOPT`/`#EXTHTTP` (user-agent e
   referrer são preservados). Deduplica por URL e normaliza `#EXTINF:None`.
3. **Classificação de país** — usa `tvg-country` (primeiro código de `BR;US`);
   se inválido/ausente, classifica por palavra inteira no nome do canal;
   fallback para `Outros (UN)` — nenhum canal é descartado por país desconhecido.
4. **Validação** — HTTP HEAD (com fallback para GET de 1 byte) em paralelo.
   URLs em cache válido ou em domínio confiável não são revalidadas.
5. **Estado** — `blacklist.txt` (URLs que falharam, TTL de 7 dias) e
   `cache_ok.txt` (URLs válidas, TTL de 2 dias) ficam em `actions/cache`,
   fora do histórico do git (e estão no `.gitignore`).
6. **Sanidade** — se o resultado for vazio ou menor que `MIN_DIFF_PCT`% do
   anterior, o job falha e o `master.m3u` atual é preservado.

## Saída

`master.m3u` agrupada por país com `group-title` reescrito
(`Brasil - Esportes`, `Outros - News`, ...), ordenada por nome de canal.

## Rodar localmente

```bash
chmod +x update_playlist.sh
./update_playlist.sh
```

Variáveis opcionais: `PARALLEL_JOBS` (64), `CACHE_MAX_AGE_DAYS` (2),
`BLACKLIST_TTL_DAYS` (7), `MIN_DIFF_PCT` (50).

## Agenda

GitHub Actions: segunda e sexta, 15:00 UTC (12:00 BRT), ou manual em
**Actions → Update IPTV Playlist → Run workflow**.
