// Autoria do Bípede de Brasa. Coordenadas na grade do desenho aprovado; a sola em repouso toca a linha 47.
(() => {
  'use strict';
  const ink = '#2c152c', deep = '#512034', umber = '#832d32', rust = '#ad3f2e', fur = '#d6532e';
  const warm = '#ef7435', orange = '#fa9844', sand = '#e7a04f', cream = '#ffcf80', sun = '#ffeba6';
  const wine = '#48203c', capeRed = '#70213f', capeMid = '#9b2b46', capeLit = '#c63b4d';
  const gold = '#e89b37', goldLight = '#ffda65', crimson = '#ca3042', red = '#ed4844';
  const round = Math.round;
  // As diagonais são traçadas por fileiras de pixels inteiros.
  function brush(ctx) {
    function poly(color, ...v) {
      let minY = Infinity, maxY = -Infinity;
      for (let i = 1; i < v.length; i += 2) {
        minY = Math.min(minY, v[i]); maxY = Math.max(maxY, v[i]);
      }
      ctx.fillStyle = color;
      for (let y = Math.floor(minY); y < maxY; y++) {
        const crossings = [];
        for (let i = 0, j = v.length - 2; i < v.length; j = i, i += 2) {
          const y1 = v[i+1], y2 = v[j+1], row = y + .5;
          if ((y1 <= row && y2 > row) || (y2 <= row && y1 > row))
            crossings.push(v[i] + (row-y1) * (v[j]-v[i]) / (y2-y1));
        }
        crossings.sort((a,b) => a-b);
        for (let i = 0; i < crossings.length; i += 2) {
          const start = Math.ceil(crossings[i]-.5), end = Math.ceil(crossings[i+1]-.5);
          ctx.fillRect(start,y,end-start,1);
        }
      }
    }
    function dot(color,x,y,w=1,h=1) {
      ctx.fillStyle = color; ctx.fillRect(round(x),round(y),w,h);
    }
    function line(color, width, ...v) {
      for (let i = 2; i < v.length; i += 2) {
        const dx=v[i]-v[i-2], dy=v[i+1]-v[i-1], steps=Math.max(1,Math.abs(dx),Math.abs(dy));
        for(let j=0;j<=steps;j++) dot(color,v[i-2]+dx*j/steps,v[i-1]+dy*j/steps,width,width);
      }
    }
    return {p:poly, d:dot, l:line};
  }

  // Cada carapaça começa na testa e fecha no focinho: inclusive o espaço antes
  // ocupado pelo topete de Brasa faz parte do contorno de cada cabeça nova.
  const coats={
    folha:{dark:'#343838',shade:'#565038',mid:'#85813e',light:'#b3ba59',shine:'#e4d380',cheek:'#ac743f',ruff:'#d89e53'},
    raio:{dark:'#592e34',shade:'#944331',mid:'#d27332',light:'#efac47',shine:'#ffe284',cheek:'#cd6b32',ruff:'#f6a94a'},
    mare:{dark:'#31304a',shade:'#425465',mid:'#537f87',light:'#77acac',shine:'#b4d9ca',cheek:'#a16560',ruff:'#dc9983'},
    sombra:{dark:'#302039',shade:'#48334e',mid:'#65405a',light:'#95516c',shine:'#b67b8b',cheek:'#925050',ruff:'#c77b67'},
    rocha:{dark:'#4c3437',shade:'#705044',mid:'#946a50',light:'#bf9269',shine:'#e2ba84',cheek:'#a96540',ruff:'#d7995d'},
  };
  const skulls={
    folha:{
      outline:[43,20,40,23,36,25,28,25,21,23,17,23,13,25,14,21,8,22,10,18,4,18,8,14,2,13,7,10,0,7,6,6,13,7,7,2,12,1,19,3,23,6,20,0,25,0,31,4,34,9,36,4,39,8,40,12,44,10,43,16],
      planes:[
        [1,2,7,9,7,17,9,24,13,17,11,9,12], [2,8,3,15,2,23,6,30,12,25,14,20,10,14,7],
        [3,9,3,15,3,23,7,27,10,21,8,16,6], [1,6,13,12,12,19,13,22,16,17,17,12,17],
        [2,12,19,18,17,22,14,23,18,19,21,15,21], [2,22,1,26,2,31,7,32,11,29,10,26,6],
        [3,22,2,26,3,28,5,29,7,26,6], [1,37,6,39,9,38,14,35,16,35,12],
      ],
      brow:[13,9,20,10,26,11,30,13,28,15,23,14,21,12,16,12],
    },
    raio:{
      outline:[43,20,40,23,36,25,28,25,21,23,15,23,18,20,9,21,14,16,6,14,13,12,4,7,13,8,7,1,16,4,11,-5,20,-1,25,4,24,-6,30,-2,33,5,35,-3,39,2,39,10,44,8,42,16],
      planes:[
        [1,7,8,16,10,22,13,19,15,14,13], [2,9,3,18,6,25,11,27,14,21,11,17,9],
        [2,13,-3,20,0,26,6,28,11,24,11,22,7], [3,14,-2,20,1,24,5,20,4],
        [2,25,-4,30,0,32,5,32,10,28,8], [3,26,-3,29,0,30,3,28,2],
        [2,36,-1,38,3,38,8,35,13,35,7],[1,11,20,16,17,22,16,21,19,18,20],
      ],
      brow:[14,8,21,9,27,11,32,14,31,16,26,14,23,12,18,11],
    },
    mare:{
      outline:[43,20,41,23,36,25,29,25,24,24,20,25,12,24,7,22,4,18,8,19,13,19,8,17,4,14,1,10,1,7,5,9,12,10,16,9,10,7,7,4,6,1,11,3,18,4,25,3,30,4,33,7,34,3,38,6,39,11,42,12,44,11,43,17],
      planes:[
        [1,2,9,7,11,15,12,21,10,25,10,24,13,17,16,12,16,6,14],
        [2,8,3,14,5,21,5,26,4,31,6,32,10,27,13,23,13,24,10,21,8,15,8,11,6],
        [3,10,4,16,6,24,5,28,5,30,7,26,7,21,7,16,8,12,6],
        [2,4,11,10,13,16,13,21,11,21,13,17,15,12,15,7,14],
        [1,6,19,14,20,20,18,23,17,21,21,17,23,11,22],
        [2,35,5,38,8,38,11,36,14,35,14,36,10],
      ],
      brow:[14,11,21,9,26,9,30,11,32,14,29,14,26,12,22,12,18,13],
    },
    sombra:{
      outline:[43,20,40,24,35,25,29,25,25,24,21,26,20,30,16,28,15,24,9,27,7,28,8,23,11,19,4,21,1,23,2,18,5,14,0,15,-3,18,-2,13,2,9,10,6,18,6,11,4,5,4,10,1,17,0,25,2,30,6,27,0,33,2,37,6,38,11,44,9,42,16],
      planes:[
        [1,-1,14,3,10,10,7,19,7,24,10,19,12,12,12,5,14,1,16],
        [2,7,3,13,1,19,1,25,3,29,7,30,11,25,12,21,8,16,5,12,4],
        [3,11,3,17,2,22,3,26,5,28,8,23,6,19,5],
        [1,3,19,8,15,13,13,19,12,22,14,18,16,11,17,5,19],
        [2,9,24,12,20,18,17,22,15,22,19,17,22,12,23],
        [1,17,25,21,22,24,20,24,22,21,25,20,28],
        [2,29,1,34,4,36,7,36,11,32,9],
      ],
      brow:[13,9,20,8,26,9,31,12,33,16,28,14,24,12,18,11],
    },
    rocha:{
      outline:[44,20,41,24,36,26,28,25,24,24,20,24,15,22,11,21,9,17,5,16,3,13,3,9,6,8,5,5,9,3,16,3,17,0,21,-1,27,0,29,3,33,2,37,5,39,8,39,12,43,11,44,15],
      planes:[
        [1,4,10,8,8,13,9,17,13,15,16,8,14,5,13],
        [2,6,6,9,4,15,4,20,7,21,10,17,12,13,9,8,8],
        [3,7,5,10,4,15,4,18,6,13,6,10,7],
        [2,18,1,22,0,27,2,31,7,31,11,26,12,23,8,19,6],
        [3,19,2,23,1,26,2,28,5,24,5,21,4],
        [1,30,4,33,3,36,5,38,9,36,13,33,10],
        [2,11,16,15,14,21,14,24,17,22,21,17,21,12,19],
        [3,12,16,17,15,21,15,22,17,17,17,15,18],
      ],
      brow:[16,11,21,9,29,9,33,12,33,16,28,14,25,12,20,13,17,13],
    },
  };
  function organicHead(ctx,element,age,wind){
    const {p}=brush(ctx), m=coats[element],skull=skulls[element];
    // As mechas do filhote começam juntas e arredondadas. Ao crescer, o dorso
    // da cabeça se estende para trás e os volumes de cada família se separam.
    function shape(color,coords){
      const points=[];
      for(let i=0;i<coords.length;i+=2){
        const x=coords[i],y=coords[i+1], reach=Math.max(0,(27-x)/27);
        const growth=age==='child'?.26:age==='young'?.12:0;
        const curve=element==='sombra'?Math.max(0,12-x)*.32:0;
        points.push(round(x+curve+(27-x)*reach*growth),round(y+(17-y)*reach*growth+wind*reach));
      }
      p(color,...points);
    }
    const planes=[m.dark,m.shade,m.mid,m.light];
    shape(ink,skull.outline);
    // O fundo é contínuo do couro cabeludo à lateral da bochecha.
    shape(m.dark,skull.outline.map((v,i)=>i%2?13+(v-13)*.94:26+(v-26)*.94));
    for(const [tone,...points] of skull.planes)shape(planes[tone],points);
    const temple={
      folha:[11,16,17,14,23,11,28,10,34,12,37,14,39,12,42,12,40,18,42,20,39,23,35,24,28,24,24,21,19,22,14,23,17,20,20,18,16,17],
      raio:[12,14,20,12,24,10,31,9,35,12,38,13,41,11,42,11,40,18,42,20,39,23,34,24,28,24,24,21,18,22,21,19,15,19,20,16],
      mare:[7,19,14,20,19,17,23,11,28,9,33,10,36,13,40,13,42,12,41,18,42,20,40,23,35,24,28,24,24,22,19,23,13,23,9,22],
      sombra:[11,23,16,19,20,15,23,11,28,10,33,10,36,13,40,12,43,11,41,18,42,20,39,23,35,24,29,24,25,22,21,24,19,27,18,24,19,21,15,22],
      rocha:[12,18,15,16,20,16,23,12,27,10,32,10,36,13,40,13,43,12,42,18,43,20,40,23,35,25,28,24,24,22,20,23,16,21],
    };
    shape(m.cheek,temple[element]);shape(m.ruff,skull.brow);
    p(fur,23,16,25,12,30,10,33,11,35,14,38,13,41,13,39,17,41,19,39,21,34,23,29,23,24,21);
    p(warm,25,14,27,12,31,11,33,12,35,15,33,18,28,17);
    p(sand,28,21,32,19,37,18,40,18,41,20,39,23,35,24,31,23);
    p(cream,30,21,33,19,38,19,40,19,40,21,38,23,34,23);
  }
  // Os topetes partem da mesma testa e abrem para trás em mechas de tamanhos diferentes.
  function head(ctx, x, y, expression, crestWind, element, age) {
    ctx.save(); ctx.translate(x,y);
    const {p,d,l}=brush(ctx);
    if(element) organicHead(ctx,element,age,crestWind);
    else {
      ctx.save(); ctx.translate(0,crestWind);
      p(ink, 30,15, 20,14, 14,12, 17,12, 11,9, 15,9, 5,6, 14,4, 20,5, 13,1, 10,0, 17,0, 24,2, 29,5, 27,0, 31,2, 35,7, 35,3, 38,7, 39,12, 36,15);
      p('#7a223a', 33,13, 21,14, 13,11, 20,11, 7,6, 14,5, 20,6, 26,8, 23,5, 13,1, 17,1, 26,4, 31,8, 28,1, 34,6, 36,10, 36,5, 38,8, 38,12);
      p(crimson, 30,10, 23,9, 17,5, 13,2, 19,2, 26,5, 30,8);
      p(red, 29,9, 24,7, 21,5, 15,2, 19,2, 25,4, 28,7);
      p(orange, 15,1, 19,1, 23,3, 27,6, 23,4, 19,3);
      p(red, 8,6, 15,5, 20,6, 24,9, 17,8, 13,7);
      l('#ff7551',1,11,5,15,5,19,6);
      p('#981f3b', 22,13, 17,12, 14,10, 20,11, 23,10, 27,11);
      p(crimson, 35,12, 33,10, 31,5, 29,2, 32,4, 35,8);
      l(red,1,29,1,32,4,34,7);
      l(orange,1,30,2,32,4);
      l(crimson,1,36,5,37,8,37,10);
      ctx.restore();
      p(ink, 19,15, 21,11, 25,9, 30,8, 33,9, 35,12, 37,10, 40,12, 44,10, 43,15, 42,17, 43,20, 41,23, 37,25, 29,25, 24,24, 20,22, 16,22, 18,20, 14,19, 12,14, 11,12);
      p(umber, 20,16, 22,12, 26,10, 30,9, 33,10, 35,13, 37,11, 40,13, 43,11, 42,15, 40,17, 42,20, 40,22, 36,24, 29,24, 22,22, 17,21, 21,19, 15,19, 12,13);
      p(fur, 22,15, 23,12, 27,10, 30,10, 33,11, 35,14, 38,12, 40,14, 39,18, 41,19, 40,21, 35,23, 29,23, 24,21);
      p(warm, 24,14, 26,11, 31,10, 33,12, 35,14, 35,18, 31,18, 27,16);
      p(rust, 13,14, 18,15, 22,16, 22,19, 18,18);
      p(warm, 13,13, 20,15, 22,16, 19,16, 16,15);
      p('#cf4e39', 17,20, 22,19, 24,17, 23,20, 20,21);
      p(orange, 40,14, 43,12, 41,15);
      p(rust, 25,17, 29,17, 31,19, 29,22, 24,21);
      p(sand, 29,21, 32,19, 37,18, 40,18, 41,20, 39,22, 36,24, 31,23);
      p(cream, 30,21, 33,19, 37,19, 39,18, 40,20, 38,22, 35,23, 31,22);
    }
    if (expression==='closed' || expression==='win') {
      l(deep,1,26,17,28,18,30,18,32,17);
      l(deep,1,37,17,38,17,40,15);
    } else {
      const eye = [
        'kkk....', 'kwwkk..', 'kwwthbk', 'kwwabbk',
        '.kwwbok', '.kwwook', '..kkok.', '...kk..',
      ];
      const iris={k:deep, w:'#fff3d6', h:'#fff7da', b:'#321b28', o:'#c37536', a:'#9a512a', t:'#66312c'};
      eye.forEach((row,j)=>[...row].forEach((c,i)=>{if(iris[c]) d(iris[c],24+i,14+j);}));
      p(ink, 36,17, 38,15, 41,14, 41,18, 40,21, 36,20);
      d('#fff0ce',37,17,3,3); d('#9a512a',38,17,2,3);
      d(ink,39,16,1,3); d('#fff0ce',38,16); d(sand,38,19);
    }
    p(cream, 23,13, 25,12, 28,12, 31,14, 32,16, 30,15, 27,14);
    l(orange,1,23,12,26,11,28,12);
    l(cream,1,37,15,38,14,40,13);
    p(cream, 29,22, 32,20, 36,20, 40,19, 41,20, 40,22, 38,24, 34,24, 30,23);
    p(ink, 35,19, 39,19, 38,21, 37,21);
    if(expression==='hurt') d(deep,34,22,2); else l(deep,1,34,22,36,22,37,21,38,22);
    ctx.restore();
  }

  function mantle(ctx, x, y, wind) {
    const {p,l}=brush(ctx);
    const tipX=2-wind*2, tipY=45-wind*4;
    p(ink, 28+x,22+y, 33+x,25+y, 28+x,35+y, 23,44-wind,15,46-wind*2,10,44-wind*2,7,41-wind*2,tipX+1,tipY+1,tipX-1,tipY-4,tipX+2,tipY-10,13-wind,31+y,20+x,25+y);
    p(wine, 28+x,23+y,32+x,25+y,25,38-wind,21,43-wind,15,45-wind*2,10,43-wind*2,8,40-wind*2,tipX,tipY,tipX+1,tipY-7,16-wind,30+y);
    p(capeRed, 26+x,23+y,30+x,24+y,22,34-wind,15,39-wind*2,10,40-wind*2,tipX+1,tipY-1,tipX+2,tipY-8,14,31+y);
    p(capeMid, 26+x,24+y,18,32-wind,9,37-wind*2,tipX+1,tipY-2,tipX+3,tipY-7,12,32+y);
    l(capeLit,1,tipX+4,tipY-7,12-wind,33-wind,20+x,28+y);
    p(gold,tipX,tipY-4,tipX+1,tipY-3,tipX+3,tipY-5,tipX+5,tipY-4,12,38-wind*2,20,33-wind,13,39-wind*2,tipX+6,tipY-2,tipX+4,tipY-3,tipX,tipY+1);
    l('#925136',1,11,43-wind*2,15,45-wind*2,19,44-wind*2);
  }
  function card(ctx,x,y) {
    const {p,d,l}=brush(ctx);
    p(ink,x,y+1,x+1,y,x+7,y,x+8,y+1,x+8,y+11,x+7,y+12,x+1,y+12,x,y+11);
    d('#a95c2c',x+1,y+1,6,10); d(goldLight,x+1,y+1,6,1);
    d(gold,x+1,y+2,1,8); d('#fff3a6',x+1,y+2); d('#ffd062',x+2,y+10,4);
    d('#651e3b',x+2,y+2,4,8); d(crimson,x+2,y+3,4,4);
    l('#ff936b',1,x+2,y+3,x+4,y+4,x+5,y+3);
    p('#9c2946',x+2,y+8,x+4,y+5,x+6,y+6,x+6,y+9,x+2,y+9);
  }

  // Joelho, calcanhar e ponta têm apoios independentes durante a passada.
  function leg(ctx, hipX,hipY, kneeX,kneeY, footX,footY, far, element) {
    const {p,d,l}=brush(ctx), fx=footX, fy=footY, kx=kneeX, ky=kneeY;
    p(ink,hipX-3,hipY-2,hipX+3,hipY-2,kx+4,ky,kx+2,ky+3,fx+2,fy-4,fx+5,fy-3,fx+7,fy-1,fx+7,fy,fx-4,fy,fx-5,fy-2,fx-3,fy-5,kx-4,ky+1);
    p(far?umber:rust,hipX-2,hipY-1,hipX+2,hipY-1,kx+3,ky,kx+1,ky+3,fx+1,fy-4,fx+5,fy-2,fx+6,fy-1,fx-4,fy-1,fx-2,fy-4,kx-3,ky);
    p(far?rust:fur,hipX-2,hipY,hipX+1,hipY-1,kx+2,ky-1,kx+1,ky+2,kx-2,ky+2,kx-3,ky);
    l(far?fur:warm,1,hipX-2,hipY,kx-2,ky);

    p(ink,fx-4,fy-3,fx+1,fy-5,fx+5,fy-4,fx+9,fy-2,fx+9,fy,fx-5,fy,fx-5,fy-2);
    p(far?rust:fur,fx-3,fy-3,fx+1,fy-4,fx+5,fy-3,fx+8,fy-2,fx+8,fy-1,fx-4,fy-1);
    d(far?warm:orange,fx-2,fy-3,3);d(far?warm:sand,fx+2,fy-3,2);
    if(element){
      const m=coats[element];
      p(far?m.dark:m.shade,kx-3,ky,kx-1,ky+2,fx,fy-4,fx+4,fy-3,fx+2,fy-2,fx-2,fy-2,fx-3,fy-4);
      l(far?m.shade:m.mid,1,kx-2,ky,fx-1,fy-4,fx+2,fy-3);
    }
    d(far?sand:cream,fx-2,fy-2,2);d(far?sand:cream,fx+2,fy-2,2);d(far?sand:cream,fx+6,fy-2,2);
  }
  function torso(ctx,x,y,element) {
    ctx.save(); ctx.translate(x,y);
    const {p,l,d}=brush(ctx);
    p(ink,25,22,32,22,36,24,36,30,35,36,32,39,28,39,23,36,21,31,21,26);
    p(umber,25,23,32,23,35,25,35,29,34,35,31,38,27,37,23,35,22,30,22,26);
    p(fur,25,23,32,23,35,25,34,30,33,34,30,36,27,35,24,32,24,27);
    p(orange,27,28,32,28,33,31,32,34,30,35,28,33);
    p(deep,23,23,29,24,34,23,35,25,34,28,31,32,29,32,25,29,23,26);
    p(sand,24,24,29,25,33,24,34,25,33,28,30,31,26,29,24,27);
    p(cream,24,24,28,25,30,26,33,24,33,27,30,30,27,28);
    if(element){
      const m=coats[element];
      p(m.cheek,22,24,25,24,27,27,29,29,27,30,24,28,23,30,22,29);
      p(m.ruff,24,24,26,25,29,28,28,29,25,27);
    }
    l(sun,1,25,25,28,26);
    ctx.restore();
  }
  function arm(ctx,sx,sy,ex,ey,hx,hy,far,element) {
    const {p,d,l}=brush(ctx);
    p(ink,sx-2,sy-2,sx+2,sy-2,sx+3,sy,ex+2,ey-1,hx+3,hy-1,hx+3,hy+1,hx+1,hy+3,hx-2,hy+3,hx-3,hy+1,hx-3,hy-2,ex-3,ey,sx-3,sy+1);
    p(far?umber:rust,sx-2,sy-1,sx+2,sy-1,ex+2,ey,hx+2,hy-1,hx+2,hy+1,hx,hy+2,hx-2,hy+2,hx-2,hy-2,ex-2,ey);
    p(far?rust:fur,sx-2,sy,sx,sy-1,sx+2,sy,ex+1,ey,ex-2,ey+1);
    l(far?fur:warm,1,sx-2,sy+1,sx-1,sy-1,sx+1,sy-1);

    p(far?rust:fur,ex-2,ey,hx-1,hy-2,hx+1,hy-2,hx+2,hy,hx+1,hy+1,hx-2,hy+1);
    l(far?fur:warm,1,ex-2,ey,hx-2,hy);
    d(far?umber:rust,hx,hy+1); d(deep,hx+2,hy);
    p(ink,hx-3,hy-2,hx,hy-3,hx+3,hy-2,hx+4,hy,hx+3,hy+3,hx+1,hy+4,hx-2,hy+3,hx-4,hy+1);
    p(far?rust:fur,hx-3,hy-1,hx,hy-2,hx+2,hy-1,hx+3,hy+1,hx+1,hy+3,hx-2,hy+2);
    p(far?fur:warm,hx-3,hy-1,hx,hy-2,hx+1,hy-1,hx,hy+1,hx-2,hy+1);
    if(element){
      // A pelagem da têmpora reaparece do ombro aos dedos. O desenho segue o cotovelo quando ele estende o braço.
      const m=coats[element], spike={folha:3,raio:2,mare:2,sombra:4,rocha:3}[element];
      p(far?m.dark:m.shade,sx-2,sy-1,sx+1,sy,ex+1,ey,hx+2,hy-2,hx+3,hy,hx+2,hy+2,hx,hy+2,hx-2,hy,ex-2,ey+1,ex-spike,ey+1);
      p(far?m.shade:m.mid,sx-2,sy,ex,ey-1,hx-1,hy-2,hx+1,hy-1,ex,ey+1,ex-spike,ey);
      l(far?m.mid:m.light,1,sx-2,sy,ex-2,ey-1,hx-2,hy-1);
    }
    d(far?umber:rust,hx+1,hy,1,2);d(far?umber:rust,hx-1,hy+2);
  }

  function choreography(a,f) {
    const s={x:0,y:0,hx:0,hy:0,wind:0,tail:0,expression:'watch',tilt:0,
      nearFoot:[18,47],farFoot:[34,47],nearKnee:[23,40],farKnee:[32,40],
      nearElbow:[18,30],farElbow:[37,29],nearHand:[16,34],farHand:[38,33]};
    if(a==='idle') {
      s.y=[0,-1,-1,0][f]; s.hy=[0,0,-1,0][f];
      s.tail=[0,0,1,1][f]; s.nearHand[1]+=[0,0,-1,-1][f];
    } else if(a==='run') {
      s.y=[1,-1,0,1,-1,0][f]; s.hx=3; s.hy=1; s.wind=2;
      s.nearFoot=[[9,44],[16,42],[27,43],[38,47],[31,46],[21,47]][f];
      s.farFoot=[[38,47],[31,46],[21,47],[9,44],[16,42],[27,43]][f];
      s.nearKnee=[[17,38],[22,39],[30,37],[33,39],[30,40],[24,40]][f];
      s.farKnee=[[35,39],[32,40],[25,40],[19,38],[22,39],[32,37]][f];
      s.nearHand=[[32,30],[29,33],[21,33],[14,31],[14,29],[21,31]][f];
      s.farHand=[[30,31],[31,34],[36,32],[41,29],[42,28],[38,30]][f];
      s.nearElbow[0]=s.nearHand[0]-3; s.farElbow[0]=s.farHand[0]-3;
    } else if(a==='walk') {
      const step=[-6,-3,3,6,3,-3][f], lift=[0,2,1,0,0,0][f];
      s.nearFoot=[18+step,47-lift]; s.farFoot=[34-step,47-[0,0,0,0,2,1][f]];
      s.nearKnee=[22+round(step/2),40-lift]; s.farKnee=[32-round(step/2),40];
      s.nearHand=[17-round(step*.55),33]; s.farHand=[38+round(step*.55),32];
      s.y=[0,-1,0,0,-1,0][f]; s.tail=lift>0?1:0;
    } else if(a==='drink'||a==='pick') {
      const reach=[0,.18,.45,.78,1,1,.54,.12][f], dip=round(4*reach);
      s.y=dip; s.x=round(reach*2);
      s.nearKnee=[21+round(reach*3),40+dip]; s.farKnee=[34+round(reach*2),40+dip];
      if(a==='drink'){
        s.hx=round(reach*5); s.hy=round(reach*6); s.nod=round(reach*24);
        s.nearHand=[18+dip,34]; s.farHand=[36+dip,33];
        s.expression=reach===1?'closed':'watch';
      } else {
        s.hx=round(reach*2); s.hy=-dip; s.y=round(reach);
        s.nearHand=[16+round(reach*29),34-round(reach*23)];
        s.nearElbow=[18+round(reach*14),30-round(reach*8)];
        s.farHand=[37-round(reach*4),32+round(reach*2)];
      }
    } else if(['blink','happy','sad','angry','watch','guard'].includes(a)) {
      s.hy=[0,-1,0,0][f]; s.tail=[0,0,1,0][f];
      if(a==='blink' && (f===1 || f===2)) s.expression='closed';
      if(a==='happy'){s.expression=f%3?'win':'watch';s.y=f===1?-2:0;s.nearHand=[16,32];}
      if(a==='sad'){s.expression='hurt';s.y=3;s.hy=2;s.nod=8;s.nearHand=[21,35];}
      if(a==='angry'){s.x=1;s.hx=2;s.nearHand=[22,29];s.farHand=[39,28];}
      if(a==='watch'){s.hx=[1,2,2,1][f];s.hy=[0,-1,0,0][f];s.farHand=[38,31];}
      if(a==='guard'){s.y=3;s.hx=-1;s.nearHand=[24,24+f%2];s.farHand=[39,24];s.nearFoot=[15,47];}
    } else if(a==='attack'||a==='critical') {
      const weight=a==='attack'?[-3,-4,4,1][f]:[-2,-4,-5,5,8,2][f];
      s.x=weight; s.y=weight<0?2:1; s.hx=weight<0?-1:2;
      s.wind=weight>0?2:0;
      s.nearElbow=weight<0?[16,28]:[27,30];
      s.nearHand=weight<0?[14,24]:[36,28];
      s.farHand=weight<0?[34,29]:[43,25];
      s.nearFoot=[weight<0?15:12,47]; s.farFoot=[weight<0?32:40,47];
    } else if(a==='power') {
      s.y=[2,3,2,0,-1,-3,-2,1][f]; s.hx=f<3?-1:0;
      s.wind=f<3?0:f<7?2:1; s.tail=f%2;
      s.nearElbow=f<3?[16,29]:[17,24]; s.nearHand=f<3?[20,26]:[15,19];
      s.farElbow=f<3?[37,28]:[40,26]; s.farHand=f<3?[33,25]:[41,20];
      if(f===5 || f===6) {s.nearFoot=[19,44];s.farFoot=[36,43];}
    } else if(a==='dodge') {
      s.x=[-2,3,8,2][f]; s.y=[2,0,-1,1][f]; s.wind=[0,2,3,1][f];
      s.hx=f===0?0:3; s.nearHand=[14,32];s.farHand=[38,28];
      s.nearFoot=f===2?[12,42]:[17,47];s.farFoot=f===2?[31,44]:[35,47];
    } else if(a==='hurt') {
      s.x=[0,-4,-2][f];s.hx=[0,-2,-1][f];s.y=[1,-2,2][f];
      s.nearHand=f===1?[14,28]:[20,31];s.farHand=f===1?[40,27]:[34,30];
      s.expression='hurt';s.wind=f===1?1:0;
    } else if(a==='eat') {
      s.y=3; s.hy=[1,0,-1,1][f]; s.hx=1;
      s.nearKnee=[20,41];s.farKnee=[36,41];
      s.nearHand=[[26,34],[31,29],[33,25],[28,31]][f];
      s.nearElbow=[22,31];s.farHand=[35,31];
      s.expression=f===2?'closed':'watch';
    } else if(a==='sleep'||a==='defeat') {
      const collapse=a==='sleep'?1:Math.min(1,f/4);
      s.y=round(9*collapse);s.hy=round(3*collapse);s.hx=round(2*collapse);
      s.nearFoot=[17,47];s.farFoot=[35,47];
      s.nearKnee=[19,44];s.farKnee=[35,45];
      s.nearHand=[22,30];s.farHand=[34,29];s.expression='closed';
      if(a==='sleep'){s.hy+=[0,-1,0,1][f];s.tilt=12;}
      else { s.tilt=[0,0,18,42,72,77][f];s.y+=f===5?1:0; }
    } else if(a==='victory') {
      s.y=[2,0,-3,-3,-2,0][f];s.hy=f<2?0:-1;s.expression=f>=3?'win':'watch';
      s.nearElbow=f<2?[18,29]:[17,23];s.nearHand=f<2?[20,26]:[16,18+(f%2)];
      s.farElbow=f<2?[35,29]:[39,24];s.farHand=f<2?[38,28]:[40,19];
      if(f===2||f===3){s.nearFoot=[18,44];s.farFoot=[34,44];}
      s.wind=f===2?1:0;
    }
    return s;
  }

  function spark(b,x,y,color=goldLight) {
    b.d(color,x-2,y,5);b.d(color,x,y-2,1,5);b.d('#fff6ce',x,y);
  }
  function flare(b,x,y,size) {
    const {p}=b;
    function flame(col,scale) {
      const verts=[-14,0,-17,-3,-9,-3,-15,-13,-8,-9,-10,-18,-3,-8,-2,-25,2,-11,7,-19,5,-8,15,-16,10,-5,18,-7,13,-2,16,0];
      p(col,...verts.map((v,i) => (i%2?y:x)+round(v*scale)));
    }
    flame('#bf3837',size);flame('#f27b27',size*.82);flame('#ffc243',size*.62);flame('#fff1a0',size*.39);
  }
  function trails(b, x, y, fire) {
    const {p,d}=b;
    const cols=fire?['#b12d38','#ff782c','#ffd353']:['#713d90','#ad69bc','#e8adf4'];
    p(cols[0],x-23,y+1,x-9,y-1,x+1,y-1,x+1,y+1,x-10,y+1,x-30,y+4);
    p(cols[1],x-18,y+5,x-8,y+3,x+1,y+3,x-4,y+5,x-24,y+7);
    p(cols[2],x-14,y+4,x-5,y+3,x-1,y+3,x-6,y+4);
    d(cols[0],x-26,y+7,4); d(cols[1],x-20,y-2,5);
  }
  function fx(ctx,a,f,front) {
    const b=brush(ctx),{p,l,d}=b;
    if (!front) {
      if((a==='critical'&&f>=3&&f<=4)||(a==='dodge'&&f>0&&f<3))
        trails(b,20+(a==='critical'?3:0),28,a==='critical');
      if(a==='power'&&f>=2&&f<=6){
        const rise=(f-2)%3;
        d(orange,7-rise,25-2*rise,2,3); d(sun,7-rise,27-2*rise);
        d(gold,41+rise,13-2*rise,1,2);
      }
      return;
    }
    if(a==='attack'&&f>=2) {
      const k=f-2;
      p(k?'#f68732':'#f0652f',32,32,40,29,45,24,47,19,46,16,43,13,47,14,50,17,50,21,47,26,41,30);
      p(k?gold:goldLight,35,31,43,27,47,22,48,18,46,15,49,17,49,21,46,26,42,29);
      if(!k) d(sun,48,18,1,3);
    }
    if(a==='critical'&&f===4) spark(b,48,26);
    if(a==='critical'&&f===5) flare(b,47,46,.72);
    if(a==='power'&&f>=2&&f<=5) {
      const k=f-2;
      l(k<2?gold:'#ff742b',2,8-k,32,11,35,23,37,34,35,43+k,29);
      l(sun,1,11,35,21,36,27,36,36,33);
      spark(b,8+k,18-k);
    }
    if(a==='power'&&f===6) {flare(b,48,47,1.1);spark(b,12,13);}
    if(a==='power'&&f===7) {l(gold,1,40,43,44,40);d(orange,53,32,2);d(goldLight,50,37);}
    if(a==='hurt'&&f) {
      spark(b,18-f,9-f,f===1?sun:orange);
      d(f===1?gold:orange,13,11-f,2);
    }

    if(a==='sleep') {
      const h=[0,-1,-3,-4][f];l('#dfaae8',1,40,19+h,43,19+h,40,22+h,43,22+h);
      if(f>1) l('#a38ec9',1,45,12+h,49,12+h,45,16+h,49,16+h);
    }
    if(a==='victory'&&f>1) {
      spark(b,17,8-(f%2)); spark(b,43,10+(f%2),orange);
      l(gold,1,37,6,39,3);d(sun,26,2-(f%2),1,2);
    }
    if(a==='defeat'&&f>3) l('#c5a5d4',1,42,21,42,18,45,16,48,17,48,19,46,20,44,19,45,18);
  }

  // A cabeça cresce antes do corpo. A capa do filhote termina junto à coxa.
  const ages={
    child:{size:4.35,head:1.18,cape:.70},
    young:{size:5.25,head:1.08,cape:.86},
    adult:{size:6,head:1,cape:1},
  };
  const surface=(width,height)=>{
    const canvas=document.createElement('canvas'); canvas.width=width;canvas.height=height;return canvas;
  };
  const shiftX=32,shiftY=26;
  function transformed(matrix,x,y){
    const p=matrix.transformPoint(new DOMPoint(x,y));return [p.x,p.y];
  }
  function atPivot(x,y,scale,angle=0){
    return new DOMMatrix().translate(x,y).rotate(angle).scale(scale).translate(-x,-y);
  }
  function render(age,pose,f,element=null) {
    const {size,head:headSize,cape:capeSize}=ages[age],s=choreography(pose,f);
    const xx=s.x, yy=s.y, hx=xx+s.hx, hy=yy+s.hy,angle=s.nod||0;
    const skull=new DOMMatrix().translate(hx,hy).multiply(atPivot(29,24,headSize,angle));
    const cloth=atPivot(28+xx,23+yy,capeSize);
    const body=surface(120,96),c=body.getContext('2d');c.imageSmoothingEnabled=false;
    c.translate(shiftX,shiftY);
    const piece=(matrix,paint)=>{
      const raw=surface(120,96),k=raw.getContext('2d');k.translate(shiftX,shiftY);paint(k);
      c.save();c.transform(matrix.a,matrix.b,matrix.c,matrix.d,matrix.e,matrix.f);
      c.drawImage(raw,-shiftX,-shiftY);c.restore();
    };
    piece(cloth,k=>mantle(k,xx,yy,s.wind));
    const hand=v=>[v[0]+xx,v[1]+yy];
    leg(c,32+xx,35+yy,...s.farKnee,...s.farFoot,true,element);
    arm(c,34+xx,25+yy,...hand(s.farElbow),...hand(s.farHand),true,element);
    torso(c,xx,yy,element);
    leg(c,25+xx,35+yy,...s.nearKnee,...s.nearFoot,false,element);
    piece(skull,k=>head(k,0,0,s.expression,s.tail,element,age));
    arm(c,23+xx,25+yy,...hand(s.nearElbow),...hand(s.nearHand),false,element);

    // O apoio da queda é o pixel mais baixo, medido depois do giro da anatomia inteira.
    let rotation=new DOMMatrix(),tilt=s.tilt;
    if(tilt){
      rotation=atPivot(27,43,1,tilt);
      const data=c.getImageData(0,0,body.width,body.height).data;
      let low=-Infinity,right=-Infinity;
      for(let j=0;j<body.height;j++)for(let i=0;i<body.width;i++){
        if(!data[(j*body.width+i)*4+3])continue;
        const [x,y]=transformed(rotation,i-shiftX+.5,j-shiftY+.5);
        low=Math.max(low,y);right=Math.max(right,x);
      }
      // Na queda a ponta da crista de Raio passa à frente do focinho. Toda a pose cabe no quadro.
      const tuck=Math.min(0,26+176/size-right);
      rotation=new DOMMatrix().translate(tuck,46.5-low).multiply(rotation);
    }
    const base=new DOMMatrix().translate(192,365).scale(size).translate(-26,-47);
    const whole=base.multiply(rotation),skullWorld=whole.multiply(skull),clothWorld=whole.multiply(cloth);
    const xy=(matrix,x,y)=>transformed(matrix,x,y).map(round);
    const joint=(matrix,x,y,angle)=>{const [px,py]=xy(matrix,x,y);return {x:px,y:py,rotation:round(angle)};};
    const near=hand(s.nearHand),far=hand(s.farHand);
    const muzzle=xy(skullWorld,37,22), grip=xy(whole,near[0]+2,near[1]-1);
    const anchors={
      mouth:muzzle,head:xy(skullWorld,29,17),eyes:xy(skullWorld,29,17),hat:joint(skullWorld,29,5,tilt+angle),
      crest:joint(skullWorld,15,7+s.tail,tilt+angle),
      hem:joint(clothWorld,3-2*s.wind,42-4*s.wind,tilt+8*s.wind),
      back:xy(whole,22+xx,26+yy),torso:xy(whole,30+xx,29+yy),belly:xy(whole,30+xx,34+yy),
      shoulderRight:xy(whole,23+xx,25+yy),shoulderLeft:xy(whole,34+xx,25+yy),
      handRight:grip,handLeft:xy(whole,...far),footRight:xy(whole,...s.nearFoot),footLeft:xy(whole,...s.farFoot),
      neck:xy(whole,29+xx,24+yy),projectile:grip,
      collar:joint(whole,23+xx,24+yy,tilt),
      card:xy(base,2+Math.min(0,xx),12+Math.floor(f%4/2)+Math.floor(yy/2)+round(tilt/7)),
    };
    // A moldura dos FX é mais larga para caber o impacto sem alterar a escala da anatomia.
    function pack(raw,world,pad){
      const cv=surface(384+pad*2,384+pad*2),k=cv.getContext('2d'); k.imageSmoothingEnabled=false;
      k.translate(pad,pad);k.transform(world.a,world.b,world.c,world.d,world.e,world.f);
      k.drawImage(raw,-shiftX,-shiftY);return cv.toDataURL('image/png').split(',')[1];
    }
    if(pose==='drink'||pose==='pick') anchors.contact=pose==='drink'?muzzle:grip;
    if(element) return {anchors,body:pack(body,whole,0)};
    const effects=[false,true].map(front=>{
      const raw=surface(120,96),k=raw.getContext('2d');k.translate(shiftX,shiftY);
      fx(k,pose,f,front);return pack(raw,base,48);
    });
    return {anchors,body:pack(body,whole,0),effects};
  }

  function powerAccent(age,frame,element){
    const cv=surface(480,480),k=cv.getContext('2d');
    if(frame>=2 && frame<=6){
      const raw=surface(80,64),r=raw.getContext('2d');
      const b=brush(r),{p,l,d}=b,step=(frame-2)%3;
      const x=5-step,y=19+step;
      if(element==='raio'){
        l('#bc6a23',2,x+3,y+7,x-1,y,x+3,y+2,x+1,y-6);
        l('#ffe363',1,x+3,y+7,x,y,x+4,y+2,x+1,y-6);
        l('#e58731',2,41,16+step,45,11+step,43,12+step,47,6+step);
        l(sun,1,41,16+step,45,11+step,43,12+step,47,6+step);
      }else if(element==='folha'){
        p('#569555',x-2,y-4,x+2,y-3,x+5,y+2,x+1,y+1,x-2,y-1);
        l('#b8db72',1,x-2,y-3,x+3,y+1);
        p('#93c464',41,14-step,42,9-step,46,7-step,45,11-step);
        d('#c4e07c',43,10-step,1,2);
      }else if(element==='mare'){
        l('#2d98a1',2,x+3,y+5,x-1,y+2,x-1,y-2,x+2,y-4);
        l('#b5ece2',1,x,y-2,x+2,y-4,x+3,y-4);
        p('#4ebcc1',43,14-step,42,12-step,44,8-step,46,12-step,46,14-step);d('#c1f5e2',44,11-step);
      }else if(element==='sombra'){
        p('#8f67aa',x-2,y-5,x,y-2,x+4,y-1,x+6,y-3,x+5,y+1,x+2,y+2,x-1,y);
        l('#c39ad3',1,x-2,y-5,x,y-2,x+3,y-1);
        l('#9b71ad',1,42,13-step,44,14-step,46,12-step,46,9-step);
      }else if(element==='rocha'){
        p('#81736b',x-2,y-2,x+1,y-4,x+5,y-2,x+4,y+1,x,y+2,x-2,y);
        l('#d8be91',1,x-1,y-2,x+1,y-3,x+4,y-2);
        p('#a2957e',42,10+step,45,8+step,47,11+step,45,13+step,42,12+step);
      }
      const scale=ages[age].size;k.imageSmoothingEnabled=false;
      k.translate(240,413);k.scale(scale,scale);k.translate(-26,-47);k.drawImage(raw,0,0);
    }
    return cv.toDataURL().split(',')[1];
  }

  function decoration(age,part){
    const {size}=ages[age],small=surface(36,30),c=small.getContext('2d');
    if(part==='card')card(c,0,0);
    else{
      const {l,d}=brush(c);l('#772f35',2,0,3,3,5,7,2);
      l(gold,1,0,2,3,4,7,1);d(goldLight,6,1,2);d(cream,1,2);
    }
    const cv=surface(Math.ceil(36*size),Math.ceil(30*size)),k=cv.getContext('2d');
    k.imageSmoothingEnabled=false;k.scale(size,size);k.drawImage(small,0,0);
    return cv.toDataURL().split(',')[1];
  }
  window.danteArt={render,decoration,powerAccent};
})();
