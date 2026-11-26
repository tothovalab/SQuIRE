#!/usr/bin/env python
# -*- coding: utf-8 -*-
#################### MODULES ###################
import sys
import os
import argparse #module that passes command-line arguments into script
import glob
import urllib.request
import tarfile
import gzip
from datetime import datetime
import zipfile
from urllib.request import urlopen
import re
import shutil
import tempfile
import warnings
from squire.utils import run, run_shell, make_dir
###################################################
def decompress(compressed, decompressed):     #Function for decompressing gzip files
    inF = gzip.open(compressed, 'rb')
    outF = open(decompressed, 'wb')
    for line in inF:
        outF.write(line)
    outF.close()

def unzip(compressed, decompressed): #unzip .zip files
    zip_ref = zipfile.ZipFile(compressed, 'r')
    zip_ref.extractall(decompressed)
    zip_ref.close()

def failed_dl(filepath):          # If the path created by previous steps is empty, break
    with open(filepath) as downloadedfile:
        for i,line in enumerate(downloadedfile):
            if "not found" in line.lower():
                return True
                break
            elif i>10: #if past line 10
                return False
                break
def make_tempfile(step, outfolder):
    tmpfile = tempfile.NamedTemporaryFile(delete=False, dir = outfolder, prefix= step +  ".tmp")
    tmpname = tmpfile.name
    tmpfile.close()
    return tmpname

def find_files(folder,pattern, wildpos):
    if wildpos == 1:
        file_list=glob.glob(folder + "/" + "*" + pattern)
    elif wildpos ==2:
        file_list=glob.glob(folder + "/" + pattern + "*")
    if len(file_list) == 0:
        raise Exception("No files found in folder; please give specific " + pattern + " file")
    else:
        return file_list
def fix_gtf(infile,outfile):
    outgtf=open(outfile,'w')
    with open(infile,'r') as gtf:
        for line in gtf:
            line = line.rstrip()
            line=line.split()
            attributes=line[8:]
            attribute_col = " ".join(attributes)
            gtf_cols = "\t".join(line[:8])
            outgtf.writelines(gtf_cols + "\t" + attribute_col + "\n")

    outgtf.close()

def sort_coord(infile, outfile,chrcol,startcol):
    chrfieldsort = "-k" + str(chrcol) + "," + str(chrcol)
    startfieldsort = "-k" + str(startcol) + "," + str(startcol) + "n"
    run(["sort",chrfieldsort,startfieldsort, infile], stdout=outfile)

def get_basename(filepath):
        filename = os.path.basename(filepath)
        filebase = os.path.splitext(filename)[0]
        return filebase


def get_script_path():
    return os.path.dirname(os.path.realpath(sys.argv[0]))

def main(**kwargs):

    ######## ARGUMENTS ###########
    #check if already args is provided, i.e. main() is called from the top level script
    args = kwargs.get('args', None)  # if no arguments, the below parser statements will be printed
    if args is None: ## i.e. standalone script called from command line in normal way
        parser = argparse.ArgumentParser(description = "Installs required software")
        parser._optionals.title = "Arguments"
        parser.add_argument("-b","--build_folder", help = "Destination folder for downloaded UCSC file(s) (optional; default='squire_build')", type=str, default="squire_build", metavar = "<folder>")
        parser.add_argument("-s","--software", help = "Install required SQuIRE software and add to PATH - specify 'all' or provide comma-separated list (no spaces) of: STAR,bedtools,samtools,stringtie (optional; default = False)" , type=str, metavar = "<software>", default=False)
        parser.add_argument("-v","--verbosity", help = "Want messages and runtime printed to stderr (optional; default=False)",  action = "store_true", default=False)
        args,extra_args = parser.parse_known_args()

    ###### I/O ############
    outfolder=args.build_folder
    software = args.software
    verbosity = args.verbosity

    ######### START TIMING SCRIPT ############
    if verbosity:
        startTime = datetime.now()
        print("start time is:" + str(startTime) + '\n', file = sys.stderr)# Prints start time
        print(os.path.basename(__file__) + '\n', file = sys.stderr) #prints script name to std err
        print("Script Arguments" + '\n' + "=================", file = sys.stderr)  #
        args_dict = vars(args)
        for option,arg in args_dict.items():
            print(str(option) + "=" + str(arg), file = sys.stderr) #prints all arguments to std err
        print("\n", file = sys.stderr)


    ######## CHECK IF FOLDER DOESN'T EXIST, OTHERWISE CREATE #########

    make_dir(outfolder)


    if software:
        avail_software=["STAR","samtools","bedtools","stringtie"]
        if software == "all":
            software = avail_software
        else:
            software = software.split(",")

        for i in software:
            if i not in avail_software:
                warnings.warn(i + " not in available software")

        # Bundled tool archives live in squire/software/ alongside this module.
        software_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "software")
        software_list = [f for f in os.listdir(software_folder) if any(i in f for i in software)]

        outfolder = os.path.abspath(outfolder)
        if verbosity:
            print("Looking for software in" +  str(software_folder) +"..." + "\n", file = sys.stderr)
        # Rather than silently (and repeatedly) appending to the user's
        # ~/.bashrc and ~/.bash_profile, collect the PATH entries and write them
        # to a single sourceable script in the build folder. The user chooses if
        # and when to add them to their shell.
        path_entries = []
        for package in software_list:
            package_path = software_folder + "/" + package
            package_file = get_basename(package).replace(".tar","")
            new_package_path = outfolder + "/" + package_file
            if verbosity:
                print("Decompressing " +  package_file +"..." + "\n", file = sys.stderr)
            with tarfile.TarFile.open(package_path, 'r') as tarredgzippedFile:
                tarredgzippedFile.extractall(new_package_path)
            if verbosity:
                print("Adding permissions for " +  package_file + "and adding to PATH..." + "\n", file = sys.stderr)
            if "bedtools" in package:
                make_folder = new_package_path + "/" "bedtools2"
                run(["make"], cwd = make_folder)
                new_package_path = make_folder + "/" + "bin"
            elif "samtools" in package:
                make_folder = new_package_path + "/" "samtools-1.1"
                run(["make"], cwd = make_folder)
                new_package_path = make_folder
            elif "STAR" in package:
                new_package_path = new_package_path + "/STAR-2.5.3a/bin/Linux_x86_64"
            elif "stringtie" in package:
                new_package_path = new_package_path + "/stringtie-1.3.3b.Linux_x86_64"
            path_entries.append(new_package_path)

        paths_file = os.path.join(outfolder, "squire_paths.sh")
        with open(paths_file, 'w') as pathsout:
            pathsout.write("#!/bin/sh\n")
            pathsout.write("# Generated by `squire Build`. Add the SQuIRE tools to your PATH by\n")
            pathsout.write("# running `source " + paths_file + "` (or add that line to your shell profile).\n")
            for entry in path_entries:
                pathsout.write("export PATH='" + entry + "':$PATH\n")
        print("Wrote PATH settings to " + paths_file + "\n"
              "To use the installed tools in this and future shells, run:\n"
              "    source " + paths_file + "\n"
              "(or add that line to your ~/.bashrc / ~/.bash_profile yourself).",
              file=sys.stderr)

    ####### STOP TIMING SCRIPT #######################
    if verbosity:
        endTime = datetime.now()
        print('end time is: '+ str(endTime) + "\n", file = sys.stderr)   # print end time
        print('it took: ' + str(endTime-startTime) + "\n", file = sys.stderr)   # print total time


#########################################################
if __name__ == "__main__":
    main()
