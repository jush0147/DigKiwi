# name env width first last
t0=$(date +%s); f=out/$1.csv; mkdir -p out
s() { for i in $(seq $1 $2); do echo $((986000+i)) $((987000+i)); done; }
TIMEFORMAT="$1 user %U"; time env $2 ${6:-X=1} ./lim small.bin+cel4.bin crossed $3 40 <<< "$(s $4 $5)" > $f
