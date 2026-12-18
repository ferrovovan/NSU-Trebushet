#!/usr/bin/env bash
#
# fc-backup.sh — копии и откат файлов FreeCAD (.FCStd). Один вызов = один файл.
#
#   ./fc-backup.sh -b защёлка-шептало      КОПИЯ: станет защёлка-шептало4.bak.FCStd (было 3)
#   ./fc-backup.sh -r защёлка-шептало      ОТКАТ: вернёт защёлка-шептало3.bak.FCStd (макс. номер)
#   ./fc-backup.sh защёлка-шептало         то же, что -r (короткая форма)
#   ./fc-backup.sh list                   показать бекапы; ★ — последний (его и вернёт -r)
#
# Флаги:
#   -b, --backup ИМЯ   сделать копию одного файла (следующий номер)
#   -r, --restore ИМЯ  восстановить один файл из последнего бекапа (макс. номер)
#   -a, --all          копии сразу всех .FCStd в каталоге — единственное исключение «не один файл»
#   -y, --yes          при откате не спрашивать подтверждение
#   -n, --dry-run      только показать, что будет сделано
#       --force        делать копию, даже если файл не менялся с прошлой копии
#   -d, --dir DIR      каталог с файлами (по умолчанию текущий)
#   -h, --help         эта справка
#
# ИМЯ можно с расширением .FCStd и без него.
# Копия «ИмяN.bak.FCStd» относится к тому основному файлу, чьё имя длиннее всего
# совпадает с ней: если рядом есть самостоятельный «Требушет1.FCStd», то
# «Требушет1.bak.FCStd» — его копия, а «Требушет2/3.bak.FCStd» — копии «Требушет.FCStd».
#
# В ~/.bashrc:  fc-b() { ~/NSU/Mechanics/scripts/fc-backup.sh -b "$1"; }   # копия
#               fc-r() { ~/NSU/Mechanics/scripts/fc-backup.sh -r "$1"; }   # откат

set -euo pipefail
shopt -s nullglob

EXT="FCStd"
DIR="."
ASSUME_YES=0
DRY_RUN=0
FORCE=0

die()  { printf 'ошибка: %s\n' "$*" >&2; exit 2; }
warn() { printf 'предупреждение: %s\n' "$*" >&2; }
run()  { if (( DRY_RUN )); then printf '    (только показ) %s\n' "$*"; else "$@"; fi; }

is_backup_name() {                   # файл — копия, а не оригинал?
  case "$1" in
    *.bak.*|*.bak) return 0 ;;
    *) return 1 ;;
  esac
}

stem_of() {                          # имя файла -> база без расширения
  local b="${1##*/}"
  if [[ $b == *.* ]]; then printf '%s\n' "${b%.*}"; else printf '%s\n' "$b"; fi
}

# основания всех основных (не копий) файлов в текущем каталоге
main_stems() {
  local f b
  for f in ./*."$EXT"; do
    if [[ -f $f ]]; then
      b=${f##*/}
      if ! is_backup_name "$b"; then printf '%s\n' "${b%.*}"; fi
    fi
  done | sort -u
  return 0
}

# кому принадлежит копия $1 (база копии, т.е. «ИмяN»); печатает имя владельца
owner_of() {
  local q="$1" best="" t rest
  while IFS= read -r t; do
    case $q in
      "$t"|"$t"[0-9]*)
        rest=${q#"$t"}
        if [[ -z $rest || $rest =~ ^[0-9]+$ ]]; then
          if (( ${#t} > ${#best} )); then best=$t; fi
        fi ;;
    esac
  done < <(main_stems)
  printf '%s\n' "$best"
  return 0
}

# бекапы файла $1: строки «НОМЕР<TAB>путь», по возрастанию номера
backups_of() {
  local path="$1" stem f b q num best
  stem=$(stem_of "$path")

  for f in ./"$stem".bak."$EXT" ./"$stem"[0-9]*.bak."$EXT"; do
    if [[ -f $f ]]; then
      b=${f##*/}
      q=${b%".bak.$EXT"}                       # «ИмяN»
      if [[ $(owner_of "$q") != "$stem" ]]; then continue; fi
      num=${q#"$stem"}
      if [[ -z $num ]]; then num=0; fi
      printf '%d\t%s\n' "$((10#$num))" "$f"
    fi
  done | sort -n
  return 0
}

# путь последнего бекапа (максимальный номер) или пусто
latest_backup() {
  local line="" last=""
  while IFS= read -r line; do last=$line; done < <(backups_of "$1")
  if [[ -n $last ]]; then printf '%s\n' "${last#*$'\t'}"; fi
  return 0
}

# следующий свободный номер копии для файла $1
next_number() {
  local path="$1" stem max=0 n=0 line junk
  stem=$(stem_of "$path")
  while IFS=$'\t' read -r line junk; do
    if [[ $line =~ ^[0-9]+$ ]] && (( line > max )); then max=$line; fi
  done < <(backups_of "$path")

  n=$((max + 1))
  while :; do
    q="$stem$n"
    if [[ ! -e "./$q.bak.$EXT" ]] && [[ $(owner_of "$q") == "$stem" ]]; then
      break
    fi
    n=$((n + 1))
  done
  printf '%s\n' "$n"
}

confirm() {
  if (( ASSUME_YES )); then return 0; fi
  if [[ ! -t 0 && ! -e /dev/tty ]]; then
    die "нужно подтверждение, а терминала нет — запустите с --yes"
  fi
  local ans
  printf '%s [д/н] ' "$1" > /dev/tty
  IFS= read -r ans < /dev/tty || ans=""
  [[ $ans =~ ^([дДyY]|д[аа]|yes)$ ]]
}

# --------------------------------- найти файл по имени (можно без расширения) --
resolve_target() {                   # $1 = имя (можно без расширения) -> путь
  local t="$1"
  if [[ -f $t ]]; then printf '%s\n' "$t"; return 0; fi
  if [[ $t != *".$EXT" && -f "$t.$EXT" ]]; then printf '%s\n' "$t.$EXT"; return 0; fi
  return 1
}

# ------------------------------------------------- бекап: новый .bak.FCStd ----
backup_one() {
  local path="$1" base stem n dest newest
  base=${path##*/}

  newest=$(latest_backup "$path") || newest=""
  if [[ -n $newest ]] && (( ! FORCE )) && cmp -s -- "$path" "$newest"; then
    printf '  без изменений  %-34s (= %s)\n' "$base" "${newest##*/}"
    return 0
  fi

  stem=$(stem_of "$path")
  n=$(next_number "$path")
  dest="./$stem$n.bak.$EXT"

  run cp -p -- "$path" "$dest"
  printf '  копия          %-34s -> %s\n' "$base" "${dest##*/}"
}

cmd_save() {
  local -a files=()
  local f
  if (( $# == 0 )); then
    while IFS= read -r f; do
      if [[ -n $f ]]; then files+=("./$f.$EXT"); fi
    done < <(main_stems)
  else
    for f in "$@"; do
      local g=$f
      if ! f=$(resolve_target "$g"); then warn "нет файла: $g"
      elif is_backup_name "${f##*/}"; then warn "это уже копия: $f"
      else files+=("$f"); fi
    done
  fi

  if (( ${#files[@]} == 0 )); then
    echo "Нет .$EXT-файлов для копирования."
    return 0
  fi

  echo "Каталог: $(pwd)"
  for f in "${files[@]}"; do backup_one "$f"; done
}

# ------------------------------------- восстановление из последнего бекапа ----
restore_one() {
  local name="$1" path base stem newest n
  if ! path=$(resolve_target "$name"); then
    warn "не нашёл файл: $name"
    return 1
  fi
  base=${path##*/}
  stem=$(stem_of "$path")

  newest=$(latest_backup "$path") || newest=""
  if [[ -z $newest ]]; then
    warn "у «$base» нет ни одного *.bak.$EXT — нечего восстанавливать"
    return 1
  fi
  n=${newest##*/}; n=${n%".bak.$EXT"}; n=${n#"$stem"}
  if [[ -z $n ]]; then n=0; fi
  if [[ ! $n =~ ^[0-9]+$ ]]; then n="?"; fi

  echo "  файл:      $base"
  echo "  из копии:   $(date -r "$newest" '+%Y-%m-%d %H:%M')   ${newest##*/}"

  if cmp -s -- "$path" "$newest"; then
    echo "  уже идентичен этой копии — пропускаю."
    return 0
  fi

  if ! confirm "  Заменить «$base» этой копией? "; then
    echo "  отменено."
    return 0
  fi

  run cp -- "$newest" "$path"
  echo "  восстановлено (копия №$n)."
}

cmd_restore() {
  echo "Каталог: $(pwd)"
  local rc=0 f
  for f in "$@"; do
    if ! restore_one "$f"; then rc=1; fi
  done
  return $rc
}

# --------------------------------------------------------------- список -------
cmd_list() {
  local -a targets=()
  local t s line b last printed=0 mark

  if (( $# )); then
    for t in "$@"; do
      if [[ -f $t ]]; then targets+=("$t")
      elif [[ -f "$t.$EXT" ]]; then targets+=("$t.$EXT")
      else warn "нет файла: $t"; fi
    done
  else
    while IFS= read -r s; do
      if [[ -n $s ]]; then targets+=("./$s.$EXT"); fi
    done < <(main_stems)
  fi

  for t in ${targets[@]+"${targets[@]}"}; do
    last=$(latest_backup "$t") || last=""
    echo "▶ ${t##*/}"
    if [[ -z $last ]]; then
      echo "   (бекапов нет)"
    else
      while IFS=$'\t' read -r _ b; do
        if [[ $b == "$last" ]]; then mark="★"; else mark=" "; fi
        printf '  %s %-44s %s\n' "$mark" "${b##*/}" "$(date -r "$b" '+%Y-%m-%d %H:%M')"
      done < <(backups_of "$t")
    fi
    printed=1
  done
  if (( printed )); then echo "★ — последний бекап, он вернётся при откате."; fi
}

usage() { awk 'NR>=3 && /^set -euo/{exit} NR>=3{sub(/^# ?/,""); print}' "$0"; }

# ------------------------------------------------- разбор аргументов ----------
ACTION=""
ARGS=()
while (( $# )); do
  case $1 in
    -h|--help|help)               usage; exit 0 ;;
    -n|--dry-run)                 DRY_RUN=1 ;;
    -y|--yes)                     ASSUME_YES=1 ;;
        --force)                  FORCE=1 ;;
    -d|--dir)                     if (( $# < 2 )); then die "нужен каталог после $1"; fi
                                  DIR=$2; shift ;;
    --dir=*)                      DIR=${1#*=} ;;
    -b|--backup|save|копия|бекап) ACTION=save ;;
    -r|--restore|restore|откат|верни) ACTION=restore ;;
    -a|--all|все)                 ACTION=save_all ;;
    list|ls|список)               ACTION=list ;;
    -*)                           die "неизвестная опция: $1 (справка: -h)" ;;
    *)                            ARGS+=("$1") ;;
  esac
  shift
done

if [[ ! -d $DIR ]]; then die "нет каталога: $DIR"; fi
cd -- "$DIR"

# без флага: имя файла = откат (короткая форма), пусто = подсказка
if [[ -z $ACTION ]]; then
  if (( ${#ARGS[@]} > 0 )); then ACTION=restore
  else die "что делаем? -b ИМЯ — копия, -r ИМЯ — откат, -a — копии всех, list — список (справка: -h)"
  fi
fi

# один вызов = один файл
if [[ $ACTION == save || $ACTION == restore ]] && (( ${#ARGS[@]} != 1 )); then
  die "один вызов — один файл: $(basename "$0") -$([[ $ACTION == save ]] && echo b || echo r) защёлка-шептало"
fi

case $ACTION in
  save)      cmd_save "${ARGS[0]}" ;;
  restore)   cmd_restore "${ARGS[0]}" ;;
  save_all)  cmd_save ;;
  list)      cmd_list ${ARGS[@]+"${ARGS[@]}"} ;;
esac
