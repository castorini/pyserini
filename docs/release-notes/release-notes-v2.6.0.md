# Pyserini Release Notes (v2.6.0)

+ **Release date:** December 29, 2026
+ **Anserini dependency:** v2.4.0
+ **Lucene dependency:** v10.5.0

## Summary of Changes

+ Updated reproductions:
  + Added SPARSEUP-v2 encoders and Lucene impact retrieval baselines for BEIR and MS MARCO V1 Passage.
  + Added support for canonical mBEIR topic IDs and standardized run and log filenames.
  + Switched AToMiC to live query encoding and automated query image preparation.
  + Updated MMEB reference scores using corrected page-level qrels for MMLongBench and ViDoSeek.
  + Updated reference scores for BEIR and ODQA.
+ Refactored two-click reproductions to share execution across collections.
+ Standardized two-click reproduction command-line options and updated CPU and GPU job lists.
+ Fixed score normalization for hybrid search with a single sparse hit and re-sorted hits after `--prcl` reranking.
+ Fixed loading of prebuilt Faiss indexes without a corresponding text index.
+ Added support for ClimbMix document IDs with zero-padded row numbers in `get_document`.
+ Simplified retrieval tests and removed redundant integration tests.
+ Reorganized the README and reproduction documentation.

## Contributors

### This Release

+ Jimmy Lin ([lintool](https://github.com/lintool))
+ Daniel Zhang ([zdann15](https://github.com/zdann15))
+ Raghav Vasudeva ([Raghav0005](https://github.com/Raghav0005))
+ m0v3np1ck ([ricky42613](https://github.com/ricky42613))
+ Allan Yang ([allannyang](https://github.com/allannyang))
+ Anusha Garg ([Anushagarg25](https://github.com/Anushagarg25))
+ blu ([phl-blu](https://github.com/phl-blu))
+ Dhruv Gupta ([Dgupta3321](https://github.com/Dgupta3321))
+ EithanY-Coder ([EithanY-Coder](https://github.com/EithanY-Coder))
+ Erfan Mohammadpour ([ErfanMohammdpour](https://github.com/ErfanMohammdpour))
+ Harsh Upadhyay ([haaaarsh4](https://github.com/haaaarsh4))
+ Ho, Tzu-I ([Juliahoyyy](https://github.com/Juliahoyyy))
+ Karim Malawany ([kmalawany](https://github.com/kmalawany))
+ Muhammad Uzair ([smuzair7](https://github.com/smuzair7))
+ parsa-ghofrani ([parsa-ghofrani](https://github.com/parsa-ghofrani))
+ Pooriya Safaei ([pooriyasafaei](https://github.com/pooriyasafaei))
+ Prabhgun Bhatia ([prabhgunbhatia](https://github.com/prabhgunbhatia))
+ Renat G. ([evil-des](https://github.com/evil-des))
+ Sahel Sharifymoghaddam ([sahel-sh](https://github.com/sahel-sh))
+ Yuyao Wang ([olivia3395](https://github.com/olivia3395))

### All Time

All contributors with five or more commits, sorted by number of commits, [according to GitHub](https://github.com/castorini/pyserini/graphs/contributors?all=1):

+ Jimmy Lin ([lintool](https://github.com/lintool))
+ Xueguang Ma ([MXueguang](https://github.com/MXueguang))
+ Xinyu (Crystina) Zhang ([crystina-z](https://github.com/crystina-z))
+ Daniel Guo ([clides](https://github.com/clides))
+ Lily Ge ([lilyjge](https://github.com/lilyjge))
+ Yuqi Liu ([yuki617](https://github.com/yuki617))
+ Sahel Sharifymoghaddam ([sahel-sh](https://github.com/sahel-sh))
+ Stephanie Hu ([stephaniewhoo](https://github.com/stephaniewhoo))
+ Jasper Xian ([jasper-xian](https://github.com/jasper-xian))
+ Johnson Han ([x65han](https://github.com/x65han))
+ Arthur Chen ([ArthurChen189](https://github.com/ArthurChen189))
+ Manveer Tamber ([manveertamber](https://github.com/manveertamber))
+ Jack Lin ([jacklin64](https://github.com/jacklin64))
+ Jheng-Hong Yang ([justram](https://github.com/justram))
+ m0v3np1ck ([ricky42613](https://github.com/ricky42613))
+ Daniel Zhang ([zdann15](https://github.com/zdann15))
+ FarmersWrap ([FarmersWrap](https://github.com/FarmersWrap))
+ Raghav Vasudeva ([Raghav0005](https://github.com/Raghav0005))
+ Minghan Li ([alexlimh](https://github.com/alexlimh))
+ Mofe Adeyemi ([Mofetoluwa](https://github.com/Mofetoluwa))
+ Catherine Zhou ([Cathrineee](https://github.com/Cathrineee))
+ Ogundepo Odunayo ([ToluClassics](https://github.com/ToluClassics))
+ sisixili ([sisixili](https://github.com/sisixili))
+ Hang Li ([hanglics](https://github.com/hanglics))
+ Ronak Pradeep ([ronakice](https://github.com/ronakice))
+ Chris Kamphuis ([Chriskamphuis](https://github.com/Chriskamphuis))
+ Habeeb Shopeju ([HAKSOAT](https://github.com/HAKSOAT))
+ Nour Jedidi ([nourj98](https://github.com/nourj98))
+ Shengyao Zhuang ([ArvinZhuang](https://github.com/ArvinZhuang))
+ Sailesh Nankani ([saileshnankani](https://github.com/saileshnankani))
+ Zeynep Akkalyoncu Yilmaz ([zeynepakkalyoncu](https://github.com/zeynepakkalyoncu))
+ Xinyu Mavis Liu ([x389liu](https://github.com/x389liu))
+ Pepijn Boers ([PepijnBoers](https://github.com/PepijnBoers))
+ Ehsan ([ehsk](https://github.com/ehsk))
+ Shivani Upadhyay ([UShivani3](https://github.com/UShivani3))
