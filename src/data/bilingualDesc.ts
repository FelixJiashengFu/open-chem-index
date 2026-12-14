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
  [/\bnon-?adiabatic|\bsharc\b|\bsurface hopping|\bfssh\b/i, '非绝热激发态动力学'],
  [/\bqm\/mm\b|\bqmmm\b/i, '多尺度 QM/MM 模拟'],
  [/\bcoarse-?grain|\bmartini\b|\bhoomd\b/i, '粗粒化与介观模拟'],
  [/\bdensity functional theory\b|\bdft\b|\bkohn-sham|\bplane-wave/i, '密度泛函理论 (DFT)'],
  [/\bgw\b|\bbethe-?salpeter|\btd-?dft\b|\bexcited state/i, 'GW/TDDFT 激发态电子结构'],
  [/\bquantum chemistry\b|\bab initio\b|\bhartree-fock|\bcoupled cluster|\bccsd|\bcasscf|\bpyscf|\bpsi4/i, '从头算量子化学'],
  [/\bquantum computing|\bvqe\b|\bqubit|\bqiskit-nature|\bopenfermion|\bpennylane/i, '量子计算化学'],
  [/\bsemiempirical|\bxtb\b|\bgfn2|\bdftb|\btight-binding|\btblite/i, '半经验/紧束缚计算'],
  [/\bwannier|\bband structure|\bfermi surface|\bdensity of states/i, 'Wannier 函数与固体能带'],
  [/\bbasis set|\bgaussian integral|\bpseudopotential|\bexchange-correlation|\blibxc/i, '量化基组与泛函积分'],
  [/\bnmr\b|\bnuclear magnetic resonance|\bdosy\b|\bchemical shift|\bj-coupling/i, '核磁共振 (NMR)'],
  [/\bmass spectrom|\bms\/ms\b|\bmsms\b|\blc-ms|\bgc-ms|\bmzml\b|\bmzxml\b|\bmaldi\b/i, '质谱分析 (MS)'],
  [/\bx-ray diffraction\b|\bxrd\b|\brietveld|\bdiffractogram|\bpair distribution function/i, 'X 射线衍射与对分布函数 (XRD/PDF)'],
  [/\bxps\b|\bxanes\b|\bexafs\b|\bxafs\b|\bx-ray absorption/i, 'X 射线吸收与光电子能谱'],
  [/\bsaxs\b|\bsans\b|\bneutron scattering/i, '小角与中子散射'],
  [/\braman\b|\bsers\b/i, '拉曼与表面增强光谱'],
  [/\bftir\b|\binfrared\b|\bir spectr|\bvibrational/i, '红外与振动光谱'],
  [/\buv-vis\b|\babsorbance|\bfluorescence\b|\bcircular dichroism/i, '紫外-可见/荧光与圆二色谱'],
  [/\bepr\b|\besr\b|\bspin dynamics|\bhyperpolarization/i, '电子顺磁共振与自旋动力学'],
  [/\bchromatograph|\bhplc\b|\buhplc\b|\bretention time/i, '色谱分离 (HPLC/GC)'],
  [/\bchemometric|\bpeak picking|\bpeak fitting|\bbaseline correction|\bdeconvolution|\bmcr-als|\bpls\b/i, '化学计量学与谱峰处理'],
  [/\bcyclic voltammetry\b|\bimpedance\b|\beis\b|\bnyquist|\bpotentiostat|\bdrt\b/i, '循环伏安与交流阻抗 (CV/EIS)'],
  [/\bbattery|\blithium|\bsolid electrolyte|\bcathode|\belectrolyte|\bsei\b|\bpybamm/i, '电化学电池建模'],
  [/\bfuel cell|\belectrocatalys|\belectrochem|\bher\b|\boer\b|\borr\b|\bco2rr|\bpourbaix|\bcorrosion/i, '电化学与电催化'],
  [/\bsmiles\b|\binchi|\bselfies\b|\bsmarts\b|\bsmirks\b|\biupac\b|\bopsin\b/i, 'SMILES/InChI/IUPAC 分子编码'],
  [/\brdkit|\bopenbabel|\bcdk\b|\bindigo\b|\bcheminformatics|\bchemoinformatics/i, '化学信息学计算'],
  [/\bconformer|\btorsion|\b3d geometry|\bstereochem|\bchirality/i, '三维构象与立体化学'],
  [/\bfingerprint|\btanimoto|\bchemical space|\bmorgan|\becfp\b|\bscaffold/i, '分子指纹与化学骨架空间'],
  [/\bformat converter|\bmol2\b|\bsdf\b|\bcml\b/i, '化学结构格式解析与转换'],
  [/\bdocking|\bautodock|\bvina\b|\bgnina\b|\bdiffdock|\bbinding affinity|\bpose/i, '分子对接与结合亲和力评估'],
  [/\bvirtual screening|\bpharmacophore|\bligand/i, '虚拟筛选与药效团'],
  [/\bqsar\b|\bqspr\b|\badmet\b|\btoxicity|\bpharmacokinetic|\bsolubility/i, 'QSAR 与 ADMET 性质预测'],
  [/\bfragment-based|\bfbdd\b|\bsbdd\b|\bprotac\b|\bmacrocycle|\bpeptide/i, '基于结构/片段的多肽药物设计'],
  [/\bchembl\b|\bpubchem\b|\bbioactivity|\bbindingdb/i, '药物生物活性数据库接口'],
  [/\bretrosynthesis|\bsynthesis planning|\broute planning|\baizynthfinder|\baskcos/i, '逆合成路线规划'],
  [/\batom mapping|\breaction prediction|\byield prediction|\breaction template/i, '化学反应预测与原子映射'],
  [/\bcatalys|\bmicrokinetic|\badsorption energy|\btransition state|\bburied volume/i, '催化机制与微动力学模拟'],
  [/\bpotential energy surface|\benergy diagram|\breaction pathway|\breaction coordinate/i, '反应路径与势能面台阶图'],
  [/\breaction database|\breaction network|\bmechanism/i, '反应网络与化学机理库'],
  [/\bcrystallograph|\bcif\b|\bmmcif\b|\bspace group|\bunit cell|\bspglib|\bwyckoff/i, '晶体学与空间群对称性'],
  [/\bmetal-organic framework|\bmof\b|\bzeolite|\bcof\b|\bporous|\bisotherm|\bpore size/i, 'MOF/沸石多孔框架材料'],
  [/\bcalphad|\bphase diagram|\bphonon|\bperovskite|\balloy|\bpoint defect|\bsolid[- ]state/i, 'CALPHAD 相图/声子与固态材料'],
  [/\bpolymer|\bcopolymer|\bmonomer|\bbigsmiles|\bpolymerization|\bsoft matter/i, '高分子聚合物与软物质'],
  [/\bhigh-throughput|\bmaterials informatics|\baiida|\bmaterials project|\boptimade|\bnomad\b/i, '高通量材料信息学与自动化'],
  [/\binteratomic potential|\bmlip\b|\bmachine learning potential|\bdeepmd|\bmace\b|\bnequip|\bchgnet|\borb/i, '机器学习原子间势 (MLIP)'],
  [/\bgraph neural network|\bgnn\b|\bmpnn\b|\bproperty prediction/i, '分子图神经网络性质预测'],
  [/\bgenerative|\bde novo\b|\bdiffusion|\bflow matching|\breinvent/i, '生成式分子与材料设计'],
  [/\bllm\b|\blanguage model|\bagent\b|\btransformer|\bchemcrow|\bchembench|\bllasmol/i, '化学大模型与科研智能体'],
  [/\bforce field|\bsmirnoff|\bopls\b|\bcharmm|\bamber\b|\bparameterization/i, '分子力场与拓扑参数化'],
  [/\bfree energy|\bmetadynamics|\balchemical|\benhanced sampling|\bfep\b|\bmbar\b|\bmmpbsa/i, '自由能计算与增强采样'],
  [/\btrajectory|\brmsd\b|\bcontact map/i, '模拟轨迹后处理与分析'],
  [/\bmonte carlo\b|\bgcmc\b/i, '蒙特卡洛与巨正则吸附模拟'],
  [/\bequation of state|\bsaft\b|\bpeng-robinson|\bunifac|\bthermodynamic|\bvle\b|\bphase equilibri|\bfugacity/i, '流体热力学状态方程与相平衡'],
  [/\bprocess simulation|\bflowsheet|\bchemical engineering|\bdistillation|\breactor/i, '化工流程与反应器模拟'],
  [/\bcombustion|\bchemical kinetics|\bignition|\bflame|\brate constant/i, '化学反应动力学与燃烧机理'],
  [/\bopentrons|\bpylabrobot|\bliquid handling|\bbayesian optimization|\bself-driving lab/i, '自驱动实验室与实验自动化'],
  [/\bflow chemistry|\bmicrofluidic|\bsyringe pump|\bdroplet/i, '连续流化学与微流控'],
  [/\beln\b|\belectronic lab notebook|\blims\b|\btext mining|\bchemdataextractor/i, '电子实验记录本与化学文献挖掘'],
  [/\bchemdraw|\bcdxml\b|\b2d editor|\bstructure editor|\bsmilesdrawer/i, '二维结构编辑与 ChemDraw 绘制'],
  [/\b3d\b|\bwebgl|\bmolstar|\b3dmol|\bavogadro|\bpymol\b|\bvmd\b|\bvisualization|\bviewer/i, '分子三维交互可视化'],
  [/\bfigure|\bplot|\bchart|\bdiagram/i, '科研绘图与谱图可视化'],
  [/\bmetabolomic/i, '代谢组学分析'],
  [/\bproteomic/i, '蛋白质组学分析'],
  [/\bprotein|\benzyme|\balphafold|\bfolding|\bcobrapy|\bsbml\b|\bmetabolic/i, '蛋白质结构与酶代谢网络'],
  [/\brna\b|\bdna\b|\bnucleic|\bglycan|\bcarbohydrate/i, '核酸三维结构与糖化学'],
  [/\bperiodic table|\bstoichiometry|\bmolar mass|\bisotop/i, '元素周期表、同位素与化学计量'],
  [/\bawesome\b|\bcurated list|\bcollection of/i, '精选开源资源导航'],
  [/\bdataset|\bbenchmark|\bcorpus\b/i, '化学数据集与评测基准'],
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
