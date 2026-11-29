import type { LoadedCatalog } from './loadCatalog';
import type { RepoRecord } from '../types/catalog';

export interface BilingualDesc {
  zh: string;
  en: string;
  hasCuratedZh: boolean;
  originalIsZh: boolean;
}

const CJK_RE = /[\u4e00-\u9fff]/;

// Chemistry technical glossary ordered roughly by specificity for clean Chinese phrase enrichment
const CHEM_GLOSSARY: [RegExp, string][] = [
  [/\bmolecular dynamics\b|\bmd simulation|\bgromacs|\blammps|\bopenmm/i, '分子动力学模拟'],
  [/\bdensity functional theory\b|\bdft\b|\bkohn-sham|\bplane-wave/i, '密度泛函理论 (DFT)'],
  [/\bquantum chemistry\b|\bab initio\b|\bhartree-fock|\bcoupled cluster|\bcasscf|\bpyscf|\bpsi4/i, '从头算量子化学'],
  [/\bsemiempirical|\bxtb\b|\bdftb|\btight-binding/i, '半经验/紧束缚计算'],
  [/\bnmr\b|\bnuclear magnetic resonance|\bdosy\b|\bchemical shift/i, '核磁共振 (NMR)'],
  [/\bmass spectrom|\bms\/ms\b|\bmsms\b|\blc-ms|\bgc-ms|\bmzml\b|\bmzxml\b/i, '质谱分析 (MS)'],
  [/\bx-ray diffraction\b|\bxrd\b|\brietveld|\bdiffractogram/i, 'X 射线衍射 (XRD)'],
  [/\bxps\b|\bxanes\b|\bexafs\b|\bx-ray absorption/i, 'X 射线能谱/吸收谱'],
  [/\braman\b/i, '拉曼光谱'],
  [/\bftir\b|\binfrared\b|\bir spectr/i, '红外光谱 (FTIR)'],
  [/\buv-vis\b|\babsorbance|\bfluorescence\b/i, '紫外-可见/荧光光谱'],
  [/\bchromatograph|\bhplc\b|\buhplc\b|\bretention time/i, '色谱分离 (HPLC/GC)'],
  [/\bchemometric|\bpeak picking|\bpeak fitting|\bbaseline correction|\bdeconvolution/i, '化学计量学与谱峰处理'],
  [/\bcyclic voltammetry\b|\bimpedance\b|\beis\b|\bnyquist|\bpotentiostat/i, '循环伏安与交流阻抗 (CV/EIS)'],
  [/\bbattery|\blithium|\bcathode|\belectrolyte|\bsei\b|\bpybamm/i, '电化学电池建模'],
  [/\belectrocatalys|\belectrochem|\bfuel cell|\bcorrosion/i, '电化学与电催化'],
  [/\bsmiles\b|\binchi|\bselfies\b|\bsmarts\b|\bsmirks\b/i, 'SMILES/InChI 分子表征'],
  [/\brdkit|\bopenbabel|\bcheminformatics|\bchemoinformatics/i, '化学信息学计算'],
  [/\bconformer|\btorsion|\b3d geometry|\bstereochem/i, '三维构象与立体化学'],
  [/\bfingerprint|\btanimoto|\bchemical space/i, '分子指纹与化学空间'],
  [/\bdocking|\bautodock|\bvina\b|\bgnina\b|\bbinding affinity/i, '分子对接与结合评估'],
  [/\bvirtual screening|\bpharmacophore|\bligand/i, '虚拟筛选与药效团'],
  [/\bqsar\b|\badmet\b|\btoxicity|\bpharmacokinetic/i, 'QSAR 与 ADMET 性质预测'],
  [/\bretrosynthesis|\bsynthesis planning|\broute planning/i, '逆合成路线规划'],
  [/\batom mapping|\breaction prediction|\byield prediction/i, '化学反应预测与原子映射'],
  [/\bcatalys|\bmicrokinetic|\badsorption energy/i, '催化与微动力学'],
  [/\bcrystallograph|\bcif\b|\bspace group|\bunit cell|\bspglib/i, '晶体学与空间群对称性'],
  [/\bmetal-organic framework|\bmof\b|\bzeolite|\bcof\b|\bporous/i, 'MOF/沸石多孔材料'],
  [/\bcalphad|\bphase diagram|\bphonon|\bperovskite|\balloy/i, '相图/声子与固态材料'],
  [/\bpolymer|\bcopolymer|\bmonomer/i, '高分子与软物质'],
  [/\binteratomic potential|\bmlip\b|\bmachine learning potential|\bdeepmd|\bmace\b|\bnequip/i, '机器学习原子间势 (MLIP)'],
  [/\bgraph neural network|\bgnn\b|\bmpnn\b|\bproperty prediction/i, '分子图神经网络性质预测'],
  [/\bgenerative|\bde novo\b|\bdiffusion/i, '生成式分子设计'],
  [/\bllm\b|\blanguage model|\bagent\b|\btransformer/i, '化学大模型与智能体'],
  [/\bforce field|\bparameterization/i, '分子力场与参数化'],
  [/\bfree energy|\bmetadynamics|\balchemical|\benhanced sampling/i, '自由能与增强采样'],
  [/\btrajectory\b/i, '模拟轨迹分析'],
  [/\bequation of state|\bthermodynamic|\bvle\b|\bphase equilibri|\bfugacity/i, '热力学与相平衡计算'],
  [/\bprocess simulation|\bflowsheet|\bchemical engineering/i, '化工流程模拟'],
  [/\bcombustion|\bkinetics\b|\bignition|\bflame/i, '化学动力学与燃烧'],
  [/\bopentrons|\bpylabrobot|\bliquid handling|\brobot|\bself-driving lab/i, '实验室自动化与机器人'],
  [/\bflow chemistry|\bmicrofluidic/i, '流动化学与微流控'],
  [/\beln\b|\belectronic lab notebook|\blims\b|\btext mining/i, '电子实验记录与文献挖掘'],
  [/\bchemdraw|\bcdxml\b|\b2d editor|\bstructure editor/i, '二维结构编辑与 ChemDraw'],
  [/\b3d\b|\bwebgl|\bmolstar|\b3dmol|\bavogadro|\bvisualization|\bviewer/i, '分子三维可视化'],
  [/\bfigure|\bplot|\bchart|\bdiagram/i, '科研作图与谱图可视化'],
  [/\bmetabolomic/i, '代谢组学'],
  [/\bproteomic/i, '蛋白质组学'],
  [/\bprotein|\benzyme|\balphafold|\bfolding/i, '蛋白结构与生化建模'],
  [/\bperiodic table|\bstoichiometry|\bmolar mass/i, '元素周期表与化学计量'],
  [/\bawesome\b|\bcurated list|\bcollection of/i, '精选开源资源导航'],
  [/\bdataset|\bbenchmark/i, '化学数据集与基准'],
];

function detectToolKindZh(text: string, isAwesome: boolean): string {
  if (isAwesome) return '精选化学开源资源导航清单';
  if (/\b(dataset|benchmark|corpus)\b/i.test(text)) return '开源数据集与评测基准';
  if (/\b(model|weights|checkpoint|pretrained|llm|transformer)\b/i.test(text)) return '预训练模型与 AI 推理工具';
  if (/\b(desktop|gui|app|workbench|interface|studio|editor|viewer)\b/i.test(text)) return '交互式桌面/网页应用工具';
  if (/\b(web|browser|react|vue|canvas|webgl|space)\b/i.test(text)) return '网页交互工具与在线应用';
  if (/\b(parser|converter|reader|writer|format|extractor|import|export)\b/i.test(text)) return '数据格式解析与转换工具';
  if (/\b(workflow|pipeline|automation|aiida|snakemake|nextflow)\b/i.test(text)) return '自动化计算与分析工作流';
  if (/\b(plugin|extension|add-on|addon|node)\b/i.test(text)) return '扩展插件与生态组件';
  if (/\b(simulator|simulation|solver|engine)\b/i.test(text)) return '数值计算与仿真引擎';
  return '开源化学软件与工具库';
}

function getPlatformContextZh(repo: RepoRecord): string {
  switch (repo.platformId) {
    case 'gitlab':
      return '托管于 GitLab 的';
    case 'huggingface':
      return '发布在 Hugging Face 的';
    case 'zenodo':
      return '归档于 Zenodo/Figshare (带 DOI) 的';
    case 'cran-bioc':
      return 'R 语言 (CRAN/Bioconductor) 生态的';
    case 'conda-pypi':
      return 'Conda/PyPI 科学包生态的';
    case 'biotools-rsd':
      return 'bio.tools / RSD 科研目录收录的';
    case 'spectro-dir':
      return '波谱与材料专业目录收录的';
    case 'journals':
      return '学术软件期刊 (JOSS/SoftwareX/CPC/JCheminf) 发表的';
    case 'sourceforge':
      return 'SourceForge 经典开源';
    case 'julia-matlab':
      return `${repo.language || 'Julia/MATLAB'} 生态的`;
    case 'maven':
      return 'Maven Central Java 生态的';
    case 'academic-web':
      return '课题组/官方主页发布的';
    default:
      return repo.language && repo.language !== 'Other' ? `基于 ${repo.language} 的` : '';
  }
}

const cacheByCatalog = new WeakMap<LoadedCatalog, Map<number, BilingualDesc>>();

export function getBilingualDescription(
  repo: RepoRecord,
  catalog: LoadedCatalog,
  curatedZh?: Record<string, string>
): BilingualDesc {
  let map = cacheByCatalog.get(catalog);
  if (!map) {
    map = new Map<number, BilingualDesc>();
    cacheByCatalog.set(catalog, map);
  }
  const hit = map.get(repo.id);
  if (hit) return hit;

  const curated = curatedZh?.[repo.fullNameLower];
  const rawDesc = repo.desc.trim();

  if (curated) {
    const res: BilingualDesc = {
      zh: curated,
      en: rawDesc,
      hasCuratedZh: true,
      originalIsZh: false,
    };
    map.set(repo.id, res);
    return res;
  }

  if (rawDesc && CJK_RE.test(rawDesc)) {
    const res: BilingualDesc = {
      zh: rawDesc,
      en: '',
      hasCuratedZh: false,
      originalIsZh: true,
    };
    map.set(repo.id, res);
    return res;
  }

  // Synthesize crisp scholarly Chinese summary from domain, subcategory, platform & glossary hits
  const combined = `${repo.fullName} ${rawDesc} ${repo.topicsLower}`;
  const dom = catalog.meta.domains[repo.primaryDomIdx];
  const domZh = dom ? dom.name_zh : '化学计算';
  const sub = repo.subIdxs.length > 0 ? catalog.subcategories[repo.subIdxs[0]] : undefined;
  const subZh = sub ? sub.name_zh : '';

  const matchedTerms: string[] = [];
  for (let i = 0; i < CHEM_GLOSSARY.length; i++) {
    const [re, label] = CHEM_GLOSSARY[i];
    if (re.test(combined) && !matchedTerms.includes(label)) {
      matchedTerms.push(label);
      if (matchedTerms.length >= 3) break;
    }
  }

  const ctxZh = getPlatformContextZh(repo);
  const kindZh = detectToolKindZh(combined, repo.isAwesome);
  const scopeZh = subZh ? `${domZh}（${subZh}）` : domZh;
  const focusZh =
    matchedTerms.length > 0
      ? `，涵盖${matchedTerms.join('、')}`
      : rawDesc
      ? ''
      : '，用于化学研究与数据处理';

  const zh = `${ctxZh}${scopeZh}领域${kindZh}${focusZh}。`;
  const en = rawDesc || `${dom?.name_en || 'Chemistry'}${sub ? ` · ${sub.name_en}` : ''} open-source tool.`;

  const res: BilingualDesc = {
    zh,
    en,
    hasCuratedZh: false,
    originalIsZh: false,
  };
  map.set(repo.id, res);
  return res;
}
