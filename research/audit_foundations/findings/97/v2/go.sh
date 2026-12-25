cd WORK/dice
i=0; for s in $(cat seeds.txt); do for salt in 6148914691236517205 11400714819323198485; do grep -q "^$s," $salt.csv 2>/dev/null || echo $s | SALT=$salt nice -n 5 ./dice >> $salt.csv; done; done; echo dice finished
