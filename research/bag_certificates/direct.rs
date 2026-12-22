// Only the dig-only case is considered. Decide from the geometry whether
// every mask that fits at rest has a straight path from the open sky.
fn direct(bt:&BitSrsTables,c:&SrsCap,h:usize,p:u8,arena:&mut Vec<SrsCap>)
    ->Option<(u32,u32,u32,u32,bool)> {
    let n=arena.len();
    let mut above=[0;3];
    // m[0] sits in ordinary row 0. Its swept cells are rows 0 and
    // higher. m[1] sweeps rows 1 and higher, and so on.
    for &row in &c.rows[2..(c.len as usize).max(2)] {above[2]|=row;}
    above[1]=above[2]|c.rows[1];
    above[0]=above[1]|c.rows[0];
    for &m in &bt.digs[p as usize][h] {
        if (0..3).any(|j|m[j]&c.rows[j]!=0) {continue;}
        if above[0]&(1<<h)!=0 || (0..3).any(|j|m[j]&above[j]!=0) {
            arena.truncate(n);return None;
        }
        let next=c.put_exact(&m,0).unwrap();
        if !arena[n..].contains(&next) {arena.push(next);}
    }
    let end=arena.len() as u32;
    Some((n as u32,end,end,end,false))
}
fn dig_or_expand(cache:&mut GameCache,bt:&BitSrsTables, cap:SrsCap,h:usize,p:u8,prep:bool)
    ->(u32,u32,u32,u32,bool) {
    let k=(cap,h as u8,p,prep);
    if cache.shortcut==2 && !prep {
        if let Some(e)=direct(bt,&cap,h,p,&mut cache.arena) {return e;}
    }
    if let Some(&e)=cache.exp_cache.get(&k){return e;}
    let e=if cache.shortcut==1 && !prep {
        direct(bt,&cap,h,p,&mut cache.arena)
            .unwrap_or_else(||expand_bitboard_into_arena(bt,&cap,h,p,false,&mut cache.arena))
    }else{expand_bitboard_into_arena(bt,&cap,h,p,prep,&mut cache.arena)};
    cache.exp_cache.insert(k,e);
    e
}
