// Valve/Speciality 부속 자재의 Description에서 Item/Mat1/Mat2/Size/Rating을 분리하는 파서
(function (root) {
    // 위에서부터 먼저 맞는 규칙이 적용되므로 구체적인 이름을 앞에 둔다
    const ITEM_RULES = [
        [/TAG PLATE|^TAG \(|TAG & NAME/, 'TAG PLATE'],
        [/SAFETY SHOWER/, 'SAFETY SHOWER'],
        [/AIR TRAP/, 'AIR TRAP'],
        [/PACKING & GASKET/, 'PACKING & GASKET SET'],
        [/GASKET (SET|KIT)/, 'GASKET SET'],
        [/PACKING SET/, 'PACKING SET'],
        [/PACKING GUIDE/, 'PACKING GUIDE'],
        [/STEM GUIDE/, 'WASHER'],
        [/HINGE PIN/, 'HINGE PIN RING'],
        [/SEAL RING/, 'SEAL RING'],
        [/SEAT RING/, 'SEAT RING'],
        [/PISTON RING/, 'PISTON RING'],
        [/SPACER/, 'SPACER RING'],
        [/BALANCE SEAL/, 'BALANCE SEAL'],
        [/BALANCE CYLINDER/, 'BALANCE CYLINDER'],
        [/PRESSURE SEAL/, 'PRESSURE SEAL'],
        [/DISK STACK/, 'DISK STACK'],
        [/O-RING/, 'O-RING'],
        [/SPRING WASHER/, 'WASHER'],
        [/SPRING/, 'SPRING'],
        [/FLUSHING/, 'FLUSHING TOOL'],
        [/HYDRO|TEST PRESSURE/, 'HYDRO TEST TOOL'],
        [/BLOW|SEAT COVER|COVER HOLDER|COVER PLATE/, 'BLOW OUT TOOL'],
        [/REMOVAL TOOL|SETTING TOOL/, 'TOOL'],
        [/SEAT HOLDER/, 'SEAT HOLDER'],
        [/EYE BOLT/, 'EYE BOLT'],
        [/TIE[- ]ROD/, 'TIE ROD'],
        [/THREADED (ROD|BAR)/, 'THREADED ROD'],
        [/TAP BOLT/, 'TAP BOLT'],
        [/FLANGE BOLT|TERMINAL BOLT/, 'BOLT'],
        [/(STUD|SUTD|CONNECTION BOLT|^A193).*(NUT|\/HH2N)|^A193/, 'STUD BOLT/NUT'],
        [/STUD|SUTD/, 'STUD BOLT'],
        [/WASHER/, 'WASHER'],
        [/\bNUT\b/, 'NUT'],
        [/SCREW/, 'SCREW'],
        [/GASKET|GSKT/, 'GASKET'],
        [/PACKING/, 'PACKING'],
        [/BLIND/, 'BLIND FLANGE'],
        [/FLANGE|^B16\.5/, 'FLANGE'],
        [/FILTER/, 'FILTER'],
        [/PIPING SPOOL/, 'TEMPORARY SPOOL'],
        [/^BODY\b/, 'PIPE BODY'],
        [/SLEEVE/, 'SLEEVE'],
        [/^PIPE\b/, 'PIPE'],
        [/HOLDER/, 'HOLDER'],
        [/ADAPTOR/, 'ADAPTOR'],
        [/YOKE/, 'YOKE'],
        [/PLUG/, 'PLUG'],
        [/^STEM\b/, 'STEM'],
        [/FUSE|BOARD|SENSOR/, 'ACTUATOR PART'],
        [/SAFETY VALVE/, 'SAFETY VALVE'],
        [/BALL VALVE/, 'BALL VALVE'],
        [/MANUAL VALVE/, 'MANUAL VALVE'],
        [/^GLOBE/, 'GLOBE VALVE'],
        [/SPARE/, 'SPARE PART'],
    ];

    // [정규식, Mat 2 표기, Mat 1 분류]
    const GRADE_RULES = [
        [/A\s?-?193[- ]?B8/, 'A193-B8', 'SS'],
        [/A\s?-?193[- ]?B7/, 'A193-B7', 'CS'],
        [/A\s?-?194[- ]?2H/, 'A194-2H', 'CS'],
        [/A-?182[- ]?F22/, 'A182-F22', 'ALLOY'],
        [/A216[- ]?WCB/, 'A216-WCB', 'CS'],
        [/A216[- ]?WCC/, 'A216-WCC', 'CS'],
        [/(?<![A-Z0-9])A-?105(?!\d)/, 'A105', 'CS'],
        [/(?<![A-Z0-9])A36(?!\d)/, 'A36', 'CS'],
        [/X20CR13/, 'X20Cr13', 'ALLOY'],
        [/X19CRMOVNBN111/, 'X19CrMoVNbN11-1', 'ALLOY'],
        [/21CRMOV57/, '21CrMoV57', 'ALLOY'],
        [/24CRMO5/, '24CrMo5', 'ALLOY'],
        [/NIMONIC ?90/, 'NIMONIC 90', 'ALLOY'],
        [/S355JR/, 'S355JR', 'CS'],
        [/S235JR/, 'S235JR', 'CS'],
        [/P250GH/, 'P250GH', 'CS'],
        [/(?<![A-Z])SS41/, 'SS41', 'CS'],
        [/S45C/, 'S45C', 'CS'],
        [/A4-70/, 'A4-70', 'SS'],
        [/SS ?304|(^|[_ ])304(?!\d)/, 'SS304', 'SS'],
        [/SS ?316|316 ?SS|(^|[_ ])316(?!\d)/, 'SS316', 'SS'],
    ];
    const SOFT_RULES = [
        [/GRAPHITE|GRAFOI+L|GRAFIT|\bGRAF\b/, 'GRAPHITE'],
        [/TFE|TEFLON/, 'PTFE'],
        [/NITRIL/, 'NITRILE'],
    ];

    const DN_INCH = { 15: '0.5', 20: '0.75', 25: '1', 32: '1.25', 40: '1.5', 50: '2', 65: '2.5', 80: '3', 100: '4', 125: '5', 150: '6', 200: '8', 250: '10', 300: '12', 350: '14', 400: '16', 450: '18', 500: '20', 600: '24' };
    const BOLT_ITEMS = ['STUD BOLT/NUT', 'STUD BOLT', 'TAP BOLT', 'BOLT', 'NUT'];
    const METRIC_ITEMS = [...BOLT_ITEMS, 'WASHER', 'SCREW', 'EYE BOLT', 'TIE ROD', 'THREADED ROD', 'PLUG'];

    // 볼트류: 인치 지름 + 길이(mm)
    function inchBoltSize(d) {
        const dia = (d.match(/(?<![A-Z\d.])(\d+[- ]\d\/\d|\d\/\d|\d+(?=\s*"|\s*-\s*(?:8)?UNC?))\s*(?:"+|-\s*(?:8)?UNC?)/) || [])[1];
        if (!dia) return '';
        const lengths = [...d.matchAll(/(?:X\s*(\d{2,3})(?!\d)|\b(\d{2,3})\s*(?:L\b|MM))/g)].map(m => (m[1] || m[2]) + 'L');
        return `${dia.replace(' ', '-')}"` + (lengths.length ? ` x ${lengths.join('/')}` : '');
    }

    // 미터 나사: M지름 x 길이. M6M/MC6S 같은 규격 기호는 지름이 아니므로 제거
    function metricSize(d) {
        const s = d.replace(/\b(M6HM|M6M|M6H|MC6S|MF6S)\b/g, ' # ');
        let m = s.match(/(?<![A-Z\d])M(\d{1,2})(?!\d)/);
        let dia = m && m[1];
        if (!dia) {
            m = s.match(/(?:#|NORDLOCK|\bLM)\s*(?:FZB\s*)?(\d{1,2})(?!\d)/);
            dia = m && m[1];
        }
        if (!dia) return '';
        const rest = s.slice(m.index + m[0].length);
        const len = rest.match(/L\s*=\s*(\d+)|\b(\d{2,4})\s*(?:L\b|MM)|^\s*[X*]\s*(\d{2,4})(?![\d,.])/);
        return `M${dia}` + (len ? ` x ${len[1] || len[2] || len[3]}L` : '');
    }

    function parseSize(d, item) {
        if (BOLT_ITEMS.includes(item)) {
            const s = inchBoltSize(d);
            if (s) return s;
        }
        if (METRIC_ITEMS.includes(item)) {
            const s = metricSize(d);
            if (s) return s;
        }
        if (item === 'ADAPTOR') return '';
        const inch = d.match(/(\d+-\d\/\d|\d\/\d|\d+(?:\.\d+)?)\s*"/);
        if (inch) return `${inch[1]}"`;
        const check = d.match(/CHECK\s+(\d+)/);
        if (check) return `${check[1]}"`;
        const dn = d.match(/\bDN\s*(\d+)/);
        if (dn) return DN_INCH[dn[1]] ? `${DN_INCH[dn[1]]}"` : `DN${dn[1]}`;
        // 원통/링 치수: ø, OD, WxHxT, D= (소수점은 . 또는 ,)
        const dim = d.match(/Ø\s*\d+(?:[.,]\d+)?(?:\s*[\/X]?\s*Ø?\s*\d+(?:[.,]\d+)?)*(?:\s*T=[\d,.\/]+)?|\d+Ø(?:\s*X\s*\d+)?|\bOD\s*\d+(?:[.,]\d+)?(?:\s*X\s*(?:ID\s*)?\d+(?:[.,]\d+)?[LT]?)*|\d+(?:[.,]\d+)?(?:X\d+(?:[.,]\d+)?)+T?|\bD=\d+(?:[.,]\d+)?/);
        return dim ? dim[0].replace(/Ø/g, 'ø').replace(/X/g, 'x').trim() : '';
    }

    function parseRating(d) {
        const range = d.match(/(\d{3,4})\s*#?\s*[-~]\s*(\d{3,4})\s*(?:#|(?=[_,]))/);
        if (range) return `CL${range[1]}-${range[2]}`;
        const m = d.match(/(\d{3,4})\s*(?:#|LB)|#\s*(\d{3,4})|\bCL\s*(\d{3,4})/);
        return m ? `CL${m[1] || m[2] || m[3]}` : '';
    }

    function parseAccessory(desc, type) {
        const full = (desc || '').toUpperCase().replace(/""/g, '"').trim();
        // "RUBBER EXPANSION JOINT (...) Loose Part_XXX" 형식은 Loose Part 뒤가 실제 품목
        const part = full.split(/LOOSE PART_/);
        const d = (part[1] || part[0]).trim();
        const rule = ITEM_RULES.find(([re]) => re.test(d));
        const item = rule ? rule[1] : ((type || '').toUpperCase() || '-');

        const grade = GRADE_RULES.find(([re]) => re.test(d));
        const soft = SOFT_RULES.find(([re]) => re.test(d));
        const mat2 = [grade && grade[1], soft && soft[1]].filter(Boolean).join(' + ');
        const mat1 = grade ? grade[2] : soft ? 'NON-METAL' : '';

        // Loose Part에 자체 사이즈가 없으면 본체(Expansion Joint) 구경을 사용
        const size = parseSize(d, item) || (part[1] ? parseSize(part[0], '') : '');

        return { item, mat1: mat1 || '-', mat2: mat2 || '-', size: size || '-', rating: parseRating(d) || '-' };
    }

    root.parseAccessory = parseAccessory;
})(typeof window !== 'undefined' ? window : globalThis);
