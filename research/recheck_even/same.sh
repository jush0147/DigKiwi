# same.sh DIR EXAM   The same decisions? DIR holds the binaries: decide_m main, decide_c the version to install, decide_r the research one.
S=$1; zcat $2 | awk -F'\t' '$3~/;/{print $4}' > $S/e.obs; awk 'NR%25==0' $S/all.tsv | cut -f2 > $S/t.obs; W="--strategy wide_v2 --samples 4 --leaf"
cmpr() { echo "$1: $(paste -d'|' $2 $3 | awk -F'|' '$1!=$2' | wc -l) of $(wc -l < $2) differ"; }
EVEN_FUTURES=1 $S/decide_r $W --threads 4 < $S/e.obs > $S/o1; $S/decide_c $W --even --threads 4 < $S/e.obs > $S/o2; cmpr "even, research and install version, exam boards" $S/o1 $S/o2
EVEN_FUTURES=1 $S/decide_r $W --threads 4 < $S/t.obs > $S/o1; $S/decide_c $W --even --threads 4 < $S/t.obs > $S/o2; cmpr "even, research and install version, whole-game boards" $S/o1 $S/o2
$S/decide_c $W --even --threads 1 < $S/t.obs > $S/o3; cmpr "even, 4 threads and 1" $S/o2 $S/o3
$S/decide_m $W --threads 4 < $S/t.obs > $S/o4; $S/decide_c $W --threads 4 < $S/t.obs > $S/o5; cmpr "without --even, main and install version" $S/o4 $S/o5; cmpr "(for scale) usual and even" $S/o5 $S/o2
$S/decide_m $W --trial-wide --threads 4 < $S/t.obs > $S/o6; $S/decide_c $W --trial-wide --threads 4 < $S/t.obs > $S/o7; cmpr "Trial without --even, main and install version" $S/o6 $S/o7
$S/decide_c $W --even --trial-wide --threads 4 < $S/t.obs > $S/o8; $S/decide_c $W --even --trial-wide --threads 1 < $S/t.obs > $S/o9; cmpr "Trial with --even, 4 threads and 1" $S/o8 $S/o9; cmpr "(for scale) Trial usual and even" $S/o7 $S/o8
