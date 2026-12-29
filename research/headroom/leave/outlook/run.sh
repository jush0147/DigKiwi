# run.sh PLAY OUT < list of seed,pieces: the console's own player with Bound and the leaving rule at 172, to the end or to where it stops. One line a game: seed,pieces listed,status,pieces
# (Bound stops only games that cannot make it any more. grade.py takes the earlier of the two for both rules.)
xargs -P4 -I{} sh -c 'i={}; s=${i%,*}; [ -s '$2'/$s ] || { '$1' --seed $s --strategy wide_v2 --samples 4 --threads 1 --leaf --bound 172 --leave 4:10 | sed -E "s/.*\"pieces\":([0-9]+).*\"status\":\"([a-z]+)\".*/$i,\2,\1/" > '$2'/$s.tmp && mv '$2'/$s.tmp '$2'/$s; }'
